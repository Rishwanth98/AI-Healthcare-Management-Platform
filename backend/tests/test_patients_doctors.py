"""Tests for Patient and Doctor CRUD, search, ownership, availability, and privacy."""

from fastapi.testclient import TestClient


def test_patient_crud_and_search(
    client: TestClient,
    admin_headers: dict[str, str],
    doctor_headers: dict[str, str],
) -> None:
    create_resp = client.post(
        "/api/patients",
        headers=admin_headers,
        json={
            "full_name": "Kiran Rao",
            "age": 42,
            "gender": "male",
            "email": "kiran.rao@example.demo",
            "phone": "+91-97777-12345",
            "address": "22 Residency Road, Bengaluru",
            "password": "PatientPass!123",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    pid = created["id"]
    assert created["patient_code"].startswith("PAT-")

    search_resp = client.get("/api/patients?search=Kiran", headers=doctor_headers)
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1

    update_resp = client.put(
        f"/api/patients/{pid}",
        headers=admin_headers,
        json={"phone": "+91-97777-99999", "age": 43},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["age"] == 43

    del_resp = client.delete(f"/api/patients/{pid}", headers=admin_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["is_active"] is False

    # Soft-deleted patients hidden by default
    hidden = client.get("/api/patients?search=Kiran", headers=admin_headers)
    assert hidden.json()["total"] == 0
    shown = client.get("/api/patients?search=Kiran&include_inactive=true", headers=admin_headers)
    assert shown.json()["total"] == 1


def test_patient_ownership_and_privacy(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    # Patient cannot list all patients
    assert client.get("/api/patients", headers=patient_headers).status_code == 403

    me = client.get("/api/patients/me", headers=patient_headers)
    assert me.status_code == 200
    own_id = me.json()["id"]

    # Patient can read and update own contact info, not toggle is_active
    assert client.get(f"/api/patients/{own_id}", headers=patient_headers).status_code == 200
    assert (
        client.put(
            f"/api/patients/{own_id}",
            headers=patient_headers,
            json={"phone": "+91-91000-88888"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/patients/{own_id}",
            headers=patient_headers,
            json={"is_active": False},
        ).status_code
        == 403
    )

    # Patient can read own appointment history
    history = client.get(f"/api/patients/{own_id}/appointments", headers=patient_headers)
    assert history.status_code == 200
    assert isinstance(history.json(), list)

    # Find another patient and confirm patient cannot read or modify them
    all_patients = client.get("/api/patients?limit=5", headers=admin_headers).json()["items"]
    other_id = next(p["id"] for p in all_patients if p["id"] != own_id)
    assert client.get(f"/api/patients/{other_id}", headers=patient_headers).status_code == 403
    assert (
        client.get(f"/api/patients/{other_id}/appointments", headers=patient_headers).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/patients/{other_id}",
            headers=patient_headers,
            json={"phone": "+91-00000-00000"},
        ).status_code
        == 403
    )


def test_doctor_crud_availability_and_schedule_privacy(
    client: TestClient,
    admin_headers: dict[str, str],
    doctor_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    # Patient cannot create doctors
    assert (
        client.post(
            "/api/doctors",
            headers=patient_headers,
            json={
                "full_name": "Dr. Unauthorized",
                "specialization": "Test",
                "email": "unauth@healthcare.demo",
                "phone": "+91-90000-00000",
            },
        ).status_code
        == 403
    )

    create_resp = client.post(
        "/api/doctors",
        headers=admin_headers,
        json={
            "full_name": "Dr. Kabir Bose",
            "specialization": "Neurology",
            "email": "kabir.bose@healthcare.demo",
            "phone": "+91-90000-55555",
            "consultation_fee": "1500.00",
            "experience_years": 11,
            "availability_slots": [
                {
                    "day_of_week": 0,
                    "start_time": "10:00:00",
                    "end_time": "14:00:00",
                    "slot_duration_minutes": 30,
                }
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    doctor = create_resp.json()
    did = doctor["id"]
    assert len(doctor["availability_slots"]) == 1

    # Filter by specialization
    filtered = client.get("/api/doctors?specialization=Neuro", headers=patient_headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Update availability
    avail_resp = client.put(
        f"/api/doctors/{did}/availability",
        headers=admin_headers,
        json={
            "slots": [
                {
                    "day_of_week": 1,
                    "start_time": "09:00:00",
                    "end_time": "13:00:00",
                    "slot_duration_minutes": 30,
                },
                {
                    "day_of_week": 3,
                    "start_time": "14:00:00",
                    "end_time": "18:00:00",
                    "slot_duration_minutes": 30,
                },
            ]
        },
    )
    assert avail_resp.status_code == 200
    assert len(avail_resp.json()["availability_slots"]) == 2

    # Schedule redacts patient names for patients, shows for admin/doctor
    cardio = client.get("/api/doctors?specialization=Cardiology", headers=admin_headers).json()[
        "items"
    ][0]
    admin_sched = client.get(f"/api/doctors/{cardio['id']}/schedule", headers=admin_headers).json()
    patient_sched = client.get(
        f"/api/doctors/{cardio['id']}/schedule", headers=patient_headers
    ).json()
    assert len(admin_sched["appointments"]) > 0
    assert admin_sched["appointments"][0]["patient_name"] is not None
    assert patient_sched["appointments"][0]["patient_name"] is None
    assert patient_sched["appointments"][0]["patient_id"] is None

    # Doctor cannot change own fee
    my_doc_id = client.get("/api/auth/me", headers=doctor_headers).json()["doctor_id"]
    assert (
        client.put(
            f"/api/doctors/{my_doc_id}",
            headers=doctor_headers,
            json={"consultation_fee": "9999.00"},
        ).status_code
        == 403
    )

    # Admin soft-deletes created doctor
    del_resp = client.delete(f"/api/doctors/{did}", headers=admin_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["is_active"] is False
