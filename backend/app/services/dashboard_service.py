"""Live database analytics service powering Dashboard Overview KPIs and charts."""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    AppointmentStatus,
    Doctor,
    Invoice,
    InvoiceStatus,
    Patient,
    User,
    UserRole,
)
from app.schemas.dashboard import (
    DashboardKPIs,
    DashboardOverviewResponse,
    MonthlyAppointmentPoint,
    MonthlyRevenuePoint,
    NoShowTrendPoint,
    StatusDistributionPoint,
)


def get_dashboard_overview(db: Session, actor: User) -> DashboardOverviewResponse:
    """Aggregate KPI cards and chart time series directly from the database."""
    appt_stmt = select(Appointment)
    inv_stmt = select(Invoice)

    if actor.role == UserRole.PATIENT:
        scope = "patient"
        patient_id = db.scalar(select(Patient.id).where(Patient.user_id == actor.id))
        if patient_id is not None:
            appt_stmt = appt_stmt.where(Appointment.patient_id == patient_id)
            inv_stmt = inv_stmt.where(Invoice.patient_id == patient_id)
        else:
            appt_stmt = appt_stmt.where(Appointment.id == -1)
            inv_stmt = inv_stmt.where(Invoice.id == -1)
        total_patients = 1 if patient_id is not None else 0
        total_doctors = (
            db.scalar(select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0
        )
    elif actor.role == UserRole.DOCTOR:
        scope = "doctor"
        doctor_id = db.scalar(select(Doctor.id).where(Doctor.user_id == actor.id))
        if doctor_id is not None:
            appt_stmt = appt_stmt.where(Appointment.doctor_id == doctor_id)
            inv_stmt = inv_stmt.join(Appointment, Invoice.appointment_id == Appointment.id).where(
                Appointment.doctor_id == doctor_id
            )
        else:
            appt_stmt = appt_stmt.where(Appointment.id == -1)
            inv_stmt = inv_stmt.where(Invoice.id == -1)
        total_patients = (
            db.scalar(select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0
        )
        total_doctors = 1 if doctor_id is not None else 0
    else:
        scope = "clinic"
        total_patients = (
            db.scalar(select(func.count(Patient.id)).where(Patient.is_active.is_(True))) or 0
        )
        total_doctors = (
            db.scalar(select(func.count(Doctor.id)).where(Doctor.is_active.is_(True))) or 0
        )

    appointments = db.scalars(appt_stmt).all()
    invoices = db.scalars(inv_stmt).all()

    status_counts: dict[str, int] = defaultdict(int)
    monthly_appt: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "completed": 0, "cancelled": 0, "no_show": 0, "scheduled": 0}
    )

    for appt in appointments:
        st = appt.status.value
        status_counts[st] += 1
        ym = appt.appointment_date.strftime("%Y-%m")
        monthly_appt[ym]["total"] += 1
        monthly_appt[ym][st] += 1

    monthly_rev: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"paid": Decimal("0.00"), "pending": Decimal("0.00")}
    )
    pending_amount = Decimal("0.00")
    pending_count = 0
    paid_amount = Decimal("0.00")

    for inv in invoices:
        ym = inv.issued_date.strftime("%Y-%m")
        if inv.status == InvoiceStatus.PAID:
            paid_amount += inv.total_amount
            monthly_rev[ym]["paid"] += inv.total_amount
        elif inv.status == InvoiceStatus.PENDING:
            pending_amount += inv.total_amount
            pending_count += 1
            monthly_rev[ym]["pending"] += inv.total_amount

    sorted_appt_months = sorted(monthly_appt.keys())
    sorted_rev_months = sorted(monthly_rev.keys())

    monthly_appointments_series = [
        MonthlyAppointmentPoint(
            month=m,
            total=monthly_appt[m]["total"],
            completed=monthly_appt[m]["completed"],
            cancelled=monthly_appt[m]["cancelled"],
            no_show=monthly_appt[m]["no_show"],
            scheduled=monthly_appt[m]["scheduled"],
        )
        for m in sorted_appt_months
    ]

    no_show_series = [
        NoShowTrendPoint(
            month=m,
            total=monthly_appt[m]["total"],
            no_show_count=monthly_appt[m]["no_show"],
            no_show_rate=round(
                (monthly_appt[m]["no_show"] / monthly_appt[m]["total"]) * 100.0, 1
            )
            if monthly_appt[m]["total"] > 0
            else 0.0,
        )
        for m in sorted_appt_months
    ]

    status_series = [
        StatusDistributionPoint(status=st.value, count=status_counts.get(st.value, 0))
        for st in AppointmentStatus
    ]

    revenue_series = [
        MonthlyRevenuePoint(
            month=m,
            paid=monthly_rev[m]["paid"].quantize(Decimal("0.01")),
            pending=monthly_rev[m]["pending"].quantize(Decimal("0.01")),
        )
        for m in sorted_rev_months
    ]

    kpis = DashboardKPIs(
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=len(appointments),
        scheduled_appointments=status_counts.get(AppointmentStatus.SCHEDULED.value, 0),
        completed_appointments=status_counts.get(AppointmentStatus.COMPLETED.value, 0),
        cancelled_appointments=status_counts.get(AppointmentStatus.CANCELLED.value, 0),
        no_show_appointments=status_counts.get(AppointmentStatus.NO_SHOW.value, 0),
        pending_payments_amount=pending_amount.quantize(Decimal("0.01")),
        pending_invoices_count=pending_count,
        paid_revenue_amount=paid_amount.quantize(Decimal("0.01")),
    )

    return DashboardOverviewResponse(
        scope=scope,
        kpis=kpis,
        monthly_appointments=monthly_appointments_series,
        status_distribution=status_series,
        monthly_revenue=revenue_series,
        no_show_trends=no_show_series,
    )
