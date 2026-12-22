"""Official MCP Python SDK v2 server exposing 7 authorized healthcare tools.

Run standalone over stdio:
    cd backend
    python -m mcp_server.server
"""

from typing import Any

from mcp.server.mcpserver import MCPServer

from mcp_server.tools import (
    execute_book_appointment,
    execute_cancel_appointment,
    execute_get_available_doctors,
    execute_get_invoice_details,
    execute_get_no_show_prediction,
    execute_get_patient_appointments,
    execute_get_patient_profile,
)

mcp_server = MCPServer(
    name="healthcare-mcp-server",
    title="CarePulse AI Healthcare MCP Server",
    description=(
        "Authorized MCP interface for synthetic healthcare platform operations. "
        "No unrestricted database or SQL access is exposed."
    ),
    instructions=(
        "Always supply a valid JWT auth_token. Never request another patient's records. "
        "Write operations (book_appointment, cancel_appointment) require confirm=true "
        "after explicit user approval."
    ),
)


@mcp_server.tool(
    name="get_patient_profile",
    description="Return the authenticated patient's profile (or specified patient_id for Admin/Doctor).",
)
def get_patient_profile(auth_token: str, patient_id: int | None = None) -> dict[str, Any]:
    return execute_get_patient_profile(auth_token=auth_token, patient_id=patient_id)


@mcp_server.tool(
    name="get_patient_appointments",
    description="List appointments scoped to the authenticated user's role and ownership.",
)
def get_patient_appointments(
    auth_token: str,
    status: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    return execute_get_patient_appointments(auth_token=auth_token, status=status, limit=limit)


@mcp_server.tool(
    name="get_available_doctors",
    description="Search active doctors optionally filtered by specialization or keyword.",
)
def get_available_doctors(
    auth_token: str,
    specialization: str | None = None,
    search: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    return execute_get_available_doctors(
        auth_token=auth_token,
        specialization=specialization,
        search=search,
        limit=limit,
    )


@mcp_server.tool(
    name="book_appointment",
    description="Book an appointment (prevents double-booking). Requires confirm=true after user approval.",
)
def book_appointment(
    auth_token: str,
    doctor_id: int,
    appointment_date: str,
    start_time: str,
    reason: str,
    patient_id: int | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    return execute_book_appointment(
        auth_token=auth_token,
        doctor_id=doctor_id,
        appointment_date=appointment_date,
        start_time=start_time,
        reason=reason,
        patient_id=patient_id,
        confirm=confirm,
    )


@mcp_server.tool(
    name="cancel_appointment",
    description="Cancel an appointment and release the time slot. Requires confirm=true after user approval.",
)
def cancel_appointment(
    auth_token: str,
    appointment_id: int,
    reason: str = "Cancelled via MCP tool",
    confirm: bool = False,
) -> dict[str, Any]:
    return execute_cancel_appointment(
        auth_token=auth_token,
        appointment_id=appointment_id,
        reason=reason,
        confirm=confirm,
    )


@mcp_server.tool(
    name="get_invoice_details",
    description="Retrieve billing summary/recent invoices or a single authorized invoice by ID.",
)
def get_invoice_details(
    auth_token: str,
    invoice_id: int | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    return execute_get_invoice_details(
        auth_token=auth_token,
        invoice_id=invoice_id,
        limit=limit,
    )


@mcp_server.tool(
    name="get_no_show_prediction",
    description="Estimate appointment no-show probability using the trained Random Forest model.",
)
def get_no_show_prediction(
    auth_token: str,
    patient_age: float | None = None,
    previous_appointment_count: int | None = None,
    previous_no_show_count: int | None = None,
    days_between_booking_and_appointment: int | None = None,
    appointment_weekday: int | None = None,
    appointment_hour: int | None = None,
    reminder_sent: bool | None = None,
    appointment_id: int | None = None,
) -> dict[str, Any]:
    return execute_get_no_show_prediction(
        auth_token=auth_token,
        patient_age=patient_age,
        previous_appointment_count=previous_appointment_count,
        previous_no_show_count=previous_no_show_count,
        days_between_booking_and_appointment=days_between_booking_and_appointment,
        appointment_weekday=appointment_weekday,
        appointment_hour=appointment_hour,
        reminder_sent=reminder_sent,
        appointment_id=appointment_id,
    )


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
