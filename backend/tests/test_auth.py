"""Tests for authentication, JWT handling, logout, and RBAC helpers."""

from datetime import timedelta

from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.dependencies import require_roles
from app.core.security import create_access_token
from app.models import User, UserRole


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_patient_registration_and_me(client: TestClient) -> None:
    payload = {
        "full_name": "Riya Sen",
        "email": "riya.sen@example.demo",
        "password": "StrongPassword!123",
        "age": 28,
        "gender": "female",
        "phone": "+91-98888-11111",
        "address": "101 Lake View Road, Bengaluru",
    }
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["role"] == "patient"
    assert data["user"]["patient_id"] is not None
    assert "hashed_password" not in data["user"]

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "riya.sen@example.demo"


def test_duplicate_registration_rejected(client: TestClient) -> None:
    payload = {
        "full_name": "Duplicate Patient",
        "email": "arjun.verma@example.demo",
        "password": "StrongPassword!123",
        "age": 30,
        "gender": "male",
        "phone": "+91-99999-00000",
        "address": "12 Test Street, Mumbai",
    }
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 409


def test_login_admin_doctor_patient_and_oauth2_form(
    client: TestClient,
    admin_headers: dict[str, str],
    doctor_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    assert client.get("/api/auth/me", headers=admin_headers).json()["role"] == "admin"
    assert client.get("/api/auth/me", headers=doctor_headers).json()["role"] == "doctor"
    assert client.get("/api/auth/me", headers=patient_headers).json()["role"] == "patient"

    form_resp = client.post(
        "/api/auth/token",
        data={"username": "arjun.verma@example.demo", "password": "PatientDemo!123"},
    )
    assert form_resp.status_code == 200
    assert form_resp.json()["access_token"]


def test_invalid_login_and_bad_tokens(client: TestClient) -> None:
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "arjun.verma@example.demo", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-jwt"}).status_code
        == 401
    )

    expired = create_access_token(
        subject=1,
        role="patient",
        expires_delta=timedelta(seconds=-10),
    )
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code
        == 401
    )


def test_logout_endpoint(client: TestClient, patient_headers: dict[str, str]) -> None:
    resp = client.post("/api/auth/logout", headers=patient_headers)
    assert resp.status_code == 200
    assert "logged out" in resp.json()["message"].lower()


def test_rbac_dependency_enforces_roles(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    client.app.add_api_route(
        "/api/_test/admin-only",
        lambda: {"ok": True},
        dependencies=[Depends(require_roles(UserRole.ADMIN))],
    )
    assert client.get("/api/_test/admin-only", headers=admin_headers).status_code == 200
    assert client.get("/api/_test/admin-only", headers=patient_headers).status_code == 403
