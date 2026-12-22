"""Tests for AI Healthcare Assistant, history persistence, ownership, and confirmations."""

from fastapi.testclient import TestClient


def test_chat_requires_authentication(client: TestClient) -> None:
    resp = client.post("/api/chat/message", json={"message": "Show my appointments"})
    assert resp.status_code == 401


def test_chat_queries_and_session_ownership(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    # 1. Appointments
    r1 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={"message": "Show my appointments"},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["tool_used"] == "get_patient_appointments"
    session_token = d1["session_token"]

    # 2. Available doctors
    r2 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={"message": "Show available Cardiology doctors", "session_token": session_token},
    )
    assert r2.status_code == 200
    assert r2.json()["tool_used"] == "get_available_doctors"
    assert r2.json()["tool_result"]["total"] >= 1

    # 3. Billing
    r3 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={"message": "Show my billing information", "session_token": session_token},
    )
    assert r3.status_code == 200
    assert r3.json()["tool_used"] == "get_invoice_details"

    # 4. Patient profile
    r4 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={"message": "Show my patient profile", "session_token": session_token},
    )
    assert r4.status_code == 200
    assert r4.json()["tool_used"] == "get_patient_profile"
    assert r4.json()["tool_result"]["email"] == "arjun.verma@example.demo"

    # 5. Session history persisted and isolated from other users
    sessions = client.get("/api/chat/sessions", headers=patient_headers).json()
    assert any(s["session_token"] == session_token for s in sessions)
    assert client.get(f"/api/chat/sessions/{session_token}", headers=admin_headers).status_code == 403


def test_chat_booking_requires_explicit_confirmation(
    client: TestClient,
    patient_headers: dict[str, str],
) -> None:
    doctors = client.get("/api/doctors?specialization=Cardiology", headers=patient_headers).json()[
        "items"
    ]
    doc_id = doctors[0]["id"]

    # Step 1: Request booking — MUST NOT execute immediately
    step1 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={"message": f"Book appointment with doctor #{doc_id} on 2027-01-12 at 11:00"},
    )
    assert step1.status_code == 200, step1.text
    d1 = step1.json()
    assert d1["requires_confirmation"] is True
    assert d1["pending_action"]["tool_name"] == "book_appointment"

    # Step 2: Explicit confirmation executes the booking
    step2 = client.post(
        "/api/chat/message",
        headers=patient_headers,
        json={
            "message": "Confirm action",
            "session_token": d1["session_token"],
            "confirm_action": True,
            "pending_action": d1["pending_action"],
        },
    )
    assert step2.status_code == 200, step2.text
    d2 = step2.json()
    assert d2["requires_confirmation"] is False
    assert d2["tool_used"] == "book_appointment"
    assert d2["tool_result"]["status"] == "scheduled"
