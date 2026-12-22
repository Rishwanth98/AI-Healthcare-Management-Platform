"""Tests for MCP Python SDK v2 server registration, authz, confirmation, and tool execution."""

import asyncio
import json

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import User
from mcp_server.server import mcp_server
from mcp_server.tools import set_session_factory
from sqlalchemy import select


def _call_mcp(tool_name: str, arguments: dict) -> dict:
    result = asyncio.run(mcp_server.call_tool(tool_name, arguments))
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured.get("result", structured) if "ok" not in structured else structured
    return json.loads(result.content[0].text)


def _bind_test_db(db_session) -> None:
    factory = sessionmaker(
        bind=db_session.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    set_session_factory(factory)


def test_mcp_exposes_all_seven_tools() -> None:
    tools = asyncio.run(mcp_server.list_tools())
    names = {t.name for t in tools}
    expected = {
        "get_patient_profile",
        "get_patient_appointments",
        "get_available_doctors",
        "book_appointment",
        "cancel_appointment",
        "get_invoice_details",
        "get_no_show_prediction",
    }
    assert expected.issubset(names)
    for t in tools:
        assert t.input_schema is not None


def test_mcp_auth_ownership_and_write_confirmations(db_session) -> None:
    _bind_test_db(db_session)

    settings = get_settings()
    admin = db_session.scalar(select(User).where(User.email == settings.seed_admin_email))
    patient = db_session.scalar(select(User).where(User.email == "arjun.verma@example.demo"))
    other_patient = db_session.scalar(select(User).where(User.email == "kavya.reddy@example.demo"))

    admin_token = create_access_token(subject=admin.id, role=admin.role.value)
    patient_token = create_access_token(subject=patient.id, role=patient.role.value)

    # 1. Invalid token rejected
    bad = _call_mcp("get_patient_profile", {"auth_token": "bad.jwt.token"})
    assert bad["ok"] is False
    assert bad["error"]["code"] == "unauthorized"

    # 2. Valid read tools scoped to authenticated patient
    prof = _call_mcp("get_patient_profile", {"auth_token": patient_token})
    assert prof["ok"] is True
    assert prof["data"]["email"] == "arjun.verma@example.demo"

    # 3. Patient CANNOT read another patient's profile
    other_id = other_patient.patient_profile.id
    denied = _call_mcp(
        "get_patient_profile",
        {"auth_token": patient_token, "patient_id": other_id},
    )
    assert denied["ok"] is False
    assert denied["error"]["code"] == "http_403"

    # 4. Doctors & billing & appointments work
    docs = _call_mcp(
        "get_available_doctors",
        {"auth_token": patient_token, "specialization": "Cardiology"},
    )
    assert docs["ok"] is True
    assert docs["data"]["total"] >= 1
    doc_id = docs["data"]["doctors"][0]["id"]

    appts = _call_mcp("get_patient_appointments", {"auth_token": patient_token})
    assert appts["ok"] is True
    assert appts["data"]["total"] >= 1

    invs = _call_mcp("get_invoice_details", {"auth_token": patient_token})
    assert invs["ok"] is True
    assert "summary" in invs["data"]

    # 5. Write confirmation REQUIRED for book_appointment
    unconfirmed = _call_mcp(
        "book_appointment",
        {
            "auth_token": patient_token,
            "doctor_id": doc_id,
            "appointment_date": "2027-01-19",
            "start_time": "10:30:00",
            "reason": "MCP booking test",
            "confirm": False,
        },
    )
    assert unconfirmed["ok"] is False
    assert unconfirmed["requires_confirmation"] is True

    # 6. Confirmed booking succeeds and writes to DB
    confirmed_book = _call_mcp(
        "book_appointment",
        {
            "auth_token": patient_token,
            "doctor_id": doc_id,
            "appointment_date": "2027-01-19",
            "start_time": "10:30:00",
            "reason": "MCP confirmed booking",
            "confirm": True,
        },
    )
    assert confirmed_book["ok"] is True, confirmed_book
    booked_id = confirmed_book["data"]["id"]

    # 7. Cancel requires confirm=True
    unconfirmed_cancel = _call_mcp(
        "cancel_appointment",
        {
            "auth_token": patient_token,
            "appointment_id": booked_id,
            "confirm": False,
        },
    )
    assert unconfirmed_cancel["ok"] is False
    assert unconfirmed_cancel["requires_confirmation"] is True

    # 8. Confirmed cancel succeeds
    confirmed_cancel = _call_mcp(
        "cancel_appointment",
        {
            "auth_token": patient_token,
            "appointment_id": booked_id,
            "confirm": True,
        },
    )
    assert confirmed_cancel["ok"] is True
    assert confirmed_cancel["data"]["status"] == "cancelled"

    # Admin can inspect other patient's profile
    admin_read = _call_mcp(
        "get_patient_profile",
        {"auth_token": admin_token, "patient_id": other_id},
    )
    assert admin_read["ok"] is True
    assert admin_read["data"]["email"] == "kavya.reddy@example.demo"
