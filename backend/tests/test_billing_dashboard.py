"""Tests for billing invoices, simulated payments, ownership, and live dashboard overview."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient


def _next_weekday(target_weekday: int, days_ahead: int = 21) -> date:
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() != target_weekday:
        d += timedelta(days=1)
    return d


def test_invoice_generation_simulated_payment_and_summary(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    own_patient = client.get("/api/patients/me", headers=patient_headers).json()
    cardio = client.get("/api/doctors?specialization=Cardiology", headers=admin_headers).json()[
        "items"
    ][0]

    # Book a fresh appointment for the patient
    appt_resp = client.post(
        "/api/appointments",
        headers=patient_headers,
        json={
            "doctor_id": cardio["id"],
            "appointment_date": _next_weekday(1).isoformat(),
            "start_time": "10:30:00",
            "reason": "Billing workflow test visit",
        },
    )
    assert appt_resp.status_code == 201
    appt_id = appt_resp.json()["id"]

    # Patient cannot generate invoices
    assert (
        client.post(
            "/api/invoices",
            headers=patient_headers,
            json={"appointment_id": appt_id},
        ).status_code
        == 403
    )

    # Admin generates invoice (defaults to doctor's fee + 5% tax)
    inv_resp = client.post(
        "/api/invoices",
        headers=admin_headers,
        json={"appointment_id": appt_id},
    )
    assert inv_resp.status_code == 201, inv_resp.text
    invoice = inv_resp.json()
    assert invoice["status"] == "pending"
    assert Decimal(invoice["total_amount"]) == Decimal(invoice["amount"]) + Decimal(
        invoice["tax_amount"]
    )

    # Duplicate invoice for same appointment rejected
    assert (
        client.post(
            "/api/invoices",
            headers=admin_headers,
            json={"appointment_id": appt_id},
        ).status_code
        == 409
    )

    # Owning patient records a simulated payment
    pay_resp = client.post(
        "/api/payments",
        headers=patient_headers,
        json={
            "invoice_id": invoice["id"],
            "payment_method": "simulated_upi",
        },
    )
    assert pay_resp.status_code == 201, pay_resp.text
    assert pay_resp.json()["payment_reference"].startswith("PAY-SIM-")

    # Invoice automatically transitioned to paid
    updated_inv = client.get(f"/api/invoices/{invoice['id']}", headers=patient_headers).json()
    assert updated_inv["status"] == "paid"
    assert Decimal(updated_inv["paid_amount"]) == Decimal(updated_inv["total_amount"])

    # Double payment rejected
    assert (
        client.post(
            "/api/payments",
            headers=patient_headers,
            json={"invoice_id": invoice["id"]},
        ).status_code
        == 400
    )

    # Summary matches live records
    summary = client.get("/api/invoices/summary", headers=admin_headers).json()
    assert summary["total_invoices"] > 0
    assert Decimal(summary["total_billed"]) == Decimal(summary["paid_amount"]) + Decimal(
        summary["pending_amount"]
    )

    # Patient invoice list is strictly own invoices
    patient_invs = client.get("/api/invoices?limit=50", headers=patient_headers).json()["items"]
    assert all(i["patient_id"] == own_patient["id"] for i in patient_invs)

    # Payments list works
    payments = client.get("/api/payments?limit=20", headers=admin_headers).json()
    assert payments["total"] >= 1


def test_dashboard_overview_live_aggregations(
    client: TestClient,
    admin_headers: dict[str, str],
    patient_headers: dict[str, str],
) -> None:
    admin_dash = client.get("/api/dashboard/overview", headers=admin_headers)
    assert admin_dash.status_code == 200, admin_dash.text
    data = admin_dash.json()
    assert data["scope"] == "clinic"
    assert data["kpis"]["total_patients"] == 12
    assert data["kpis"]["total_doctors"] == 5
    assert data["kpis"]["total_appointments"] == 28
    assert len(data["monthly_appointments"]) >= 3
    assert len(data["status_distribution"]) == 4
    assert len(data["monthly_revenue"]) >= 1
    assert len(data["no_show_trends"]) == len(data["monthly_appointments"])

    # Patient scope is strictly restricted to their own records
    patient_dash = client.get("/api/dashboard/overview", headers=patient_headers).json()
    assert patient_dash["scope"] == "patient"
    assert patient_dash["kpis"]["total_patients"] == 1
    assert patient_dash["kpis"]["total_appointments"] < admin_dash.json()["kpis"]["total_appointments"]
