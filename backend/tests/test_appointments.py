"""Tests for appointment booking, double-booking prevention, filters, and RBAC."""

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _next_weekday(target_weekday: int, days_ahead: int = 14) -> date:
    """Return a future date matching target_weekday (0=Mon .. 6=Sun)."""
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() != target_weekday:
        d += timedelta(days=1)
    return d


def test_book_double_book_cancel_and_rebook(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    cardio = client.get("/api/doctors?specialization=Cardiology", headers=admin_headers).json()[
        "items"
    ][0]
    appt_day = _next_weekday(0)  # Dr. Aanya works Mon-Fri 09:00-17:00

    # Patient books for self (patient_id omitted)
    book_resp = client.post(
        "/api/appointments",
        headers=patient_headers,
        json={
            "doctor_id": cardio["id"],
            "appointment_date": appt_day.isoformat(),
            "start_time": "10:00:00",
            "reason": "Routine cardiac follow-up",
        },
    )
    assert book_resp.status_code == 201, book_resp.text
    appt_id = book_resp.json()["id"]
    assert book_resp.json()["status"] == "scheduled"

    # Double booking exact same doctor + date + time MUST return 409
    dup_resp = client.post(
        "/api/appointments",
        headers=admin_headers,
        json={
            "patient_id": book_resp.json()["patient_id"],
            "doctor_id": cardio["id"],
            "appointment_date": appt_day.isoformat(),
            "start_time": "10:00:00",
            "reason": "Duplicate booking attempt",
        },
    )
    assert dup_resp.status_code == 409

    # Outside availability hours (20:00) MUST return 400
    outside_resp = client.post(
        "/api/appointments",
        headers=patient_headers,
        json={
            "doctor_id": cardio["id"],
            "appointment_date": appt_day.isoformat(),
            "start_time": "20:00:00",
            "reason": "Late night request",
        },
    )
    assert outside_resp.status_code == 400

    # Cancel frees the slot
    cancel_resp = client.post(
        f"/api/appointments/{appt_id}/cancel",
        headers=patient_headers,
        json={"cancellation_reason": "Travel conflict"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Rebooking the freed slot succeeds
    rebook_resp = client.post(
        "/api/appointments",
        headers=patient_headers,
        json={
            "doctor_id": cardio["id"],
            "appointment_date": appt_day.isoformat(),
            "start_time": "10:00:00",
            "reason": "Rebooked consultation",
        },
    )
    assert rebook_resp.status_code == 201, rebook_resp.text


def test_appointment_filters_status_and_rbac(
    client: TestClient,
    admin_headers: dict[str, str],
    doctor_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    own_patient = client.get("/api/patients/me", headers=patient_headers).json()
    all_patients = client.get("/api/patients?limit=5", headers=admin_headers).json()["items"]
    other_patient_id = next(p["id"] for p in all_patients if p["id"] != own_patient["id"])

    # Patient cannot book for another patient
    cardio = client.get("/api/doctors?specialization=Cardiology", headers=admin_headers).json()[
        "items"
    ][0]
    appt_day = _next_weekday(2)
    assert (
        client.post(
            "/api/appointments",
            headers=patient_headers,
            json={
                "patient_id": other_patient_id,
                "doctor_id": cardio["id"],
                "appointment_date": appt_day.isoformat(),
                "start_time": "11:00:00",
                "reason": "Unauthorized booking",
            },
        ).status_code
        == 403
    )

    # Patient list is strictly scoped to own records
    patient_list = client.get("/api/appointments?limit=50", headers=patient_headers).json()["items"]
    assert len(patient_list) > 0
    assert all(a["patient_id"] == own_patient["id"] for a in patient_list)

    # Filter by doctor and status works for Admin
    filtered = client.get(
        f"/api/appointments?doctor_id={cardio['id']}&status=scheduled",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert all(
        a["doctor_id"] == cardio["id"] and a["status"] == "scheduled"
        for a in filtered.json()["items"]
    )

    # Patient cannot set status to completed
    sched = next(a for a in patient_list if a["status"] == "scheduled")
    assert (
        client.put(
            f"/api/appointments/{sched['id']}",
            headers=patient_headers,
            json={"status": "completed"},
        ).status_code
        == 403
    )

    # Doctor can mark their own appointment completed
    doc_list = client.get("/api/appointments?status=scheduled", headers=doctor_headers).json()[
        "items"
    ]
    assert len(doc_list) > 0
    status_resp = client.patch(
        f"/api/appointments/{doc_list[0]['id']}/status",
        headers=doctor_headers,
        json={"status": "completed", "notes": "Visit completed normally."},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "completed"
