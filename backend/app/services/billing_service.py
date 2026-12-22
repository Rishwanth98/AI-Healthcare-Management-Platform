"""Billing, invoicing, and simulated payment ledger business logic."""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Appointment,
    Doctor,
    Invoice,
    InvoiceStatus,
    Patient,
    Payment,
    PaymentStatus,
    User,
    UserRole,
)
from app.schemas.billing import (
    BillingSummaryResponse,
    InvoiceCreate,
    InvoiceListResponse,
    InvoiceOut,
    PaymentCreate,
    PaymentListResponse,
    PaymentOut,
)
from app.services.audit import log_audit_event


def _to_payment_out(payment: Payment) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        payment_reference=payment.payment_reference,
        invoice_id=payment.invoice_id,
        invoice_number=payment.invoice.invoice_number,
        patient_name=payment.invoice.patient.full_name,
        amount_paid=payment.amount_paid,
        payment_method=payment.payment_method,
        status=payment.status,
        paid_at=payment.paid_at,
        notes=payment.notes,
        created_at=payment.created_at,
    )


def _paid_total_for_invoice(invoice: Invoice) -> Decimal:
    return sum(
        (p.amount_paid for p in invoice.payments if p.status == PaymentStatus.PAID),
        Decimal("0.00"),
    )


def _to_invoice_out(invoice: Invoice) -> InvoiceOut:
    return InvoiceOut(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        appointment_id=invoice.appointment_id,
        appointment_code=invoice.appointment.appointment_code,
        patient_id=invoice.patient_id,
        patient_name=invoice.patient.full_name,
        doctor_name=invoice.appointment.doctor.full_name,
        amount=invoice.amount,
        tax_amount=invoice.tax_amount,
        total_amount=invoice.total_amount,
        paid_amount=_paid_total_for_invoice(invoice),
        status=invoice.status,
        issued_date=invoice.issued_date,
        due_date=invoice.due_date,
        description=invoice.description,
        payments=[_to_payment_out(p) for p in invoice.payments],
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
    )


def _load_invoice_or_404(db: Session, invoice_id: int) -> Invoice:
    invoice = db.scalar(
        select(Invoice)
        .options(
            selectinload(Invoice.patient),
            selectinload(Invoice.appointment).selectinload(Appointment.doctor),
            selectinload(Invoice.payments)
            .selectinload(Payment.invoice)
            .selectinload(Invoice.patient),
        )
        .where(Invoice.id == invoice_id)
    )
    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found.",
        )
    return invoice


def _assert_invoice_access(user: User, invoice: Invoice) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.PATIENT and invoice.patient.user_id == user.id:
        return
    if user.role == UserRole.DOCTOR and invoice.appointment.doctor.user_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access this invoice.",
    )


def create_invoice(db: Session, payload: InvoiceCreate, actor: User) -> InvoiceOut:
    appt = db.scalar(
        select(Appointment)
        .options(
            selectinload(Appointment.doctor),
            selectinload(Appointment.patient),
            selectinload(Appointment.invoice),
        )
        .where(Appointment.id == payload.appointment_id)
    )
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    if appt.invoice is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An invoice already exists for this appointment.",
        )

    base_amount = (
        payload.amount if payload.amount is not None else appt.doctor.consultation_fee
    ).quantize(Decimal("0.01"))
    tax_amount = (base_amount * payload.tax_rate).quantize(Decimal("0.01"))
    total_amount = (base_amount + tax_amount).quantize(Decimal("0.01"))
    today = date.today()

    invoice = Invoice(
        invoice_number=f"INV-{today.year}-{uuid.uuid4().hex[:6].upper()}",
        appointment_id=appt.id,
        patient_id=appt.patient_id,
        amount=base_amount,
        tax_amount=tax_amount,
        total_amount=total_amount,
        status=InvoiceStatus.PENDING,
        issued_date=today,
        due_date=payload.due_date or (today + timedelta(days=14)),
        description=payload.description
        or f"Consultation with {appt.doctor.full_name} ({appt.doctor.specialization})",
    )
    db.add(invoice)
    db.flush()

    log_audit_event(
        db,
        user_id=actor.id,
        action="INVOICE_CREATED",
        resource_type="invoice",
        resource_id=invoice.id,
        details={
            "invoice_number": invoice.invoice_number,
            "appointment_id": appt.id,
            "total_amount": str(total_amount),
        },
    )
    db.commit()
    return _to_invoice_out(_load_invoice_or_404(db, invoice.id))


def list_invoices(
    db: Session,
    actor: User,
    *,
    invoice_status: InvoiceStatus | None = None,
    patient_id: int | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> InvoiceListResponse:
    stmt = (
        select(Invoice)
        .join(Patient, Invoice.patient_id == Patient.id)
        .join(Appointment, Invoice.appointment_id == Appointment.id)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .options(
            selectinload(Invoice.patient),
            selectinload(Invoice.appointment).selectinload(Appointment.doctor),
            selectinload(Invoice.payments)
            .selectinload(Payment.invoice)
            .selectinload(Invoice.patient),
        )
    )

    if actor.role == UserRole.PATIENT:
        stmt = stmt.where(Patient.user_id == actor.id)
    elif actor.role == UserRole.DOCTOR:
        stmt = stmt.where(Doctor.user_id == actor.id)

    if invoice_status is not None:
        stmt = stmt.where(Invoice.status == invoice_status)
    if patient_id is not None:
        stmt = stmt.where(Invoice.patient_id == patient_id)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Invoice.invoice_number.ilike(term),
                Appointment.appointment_code.ilike(term),
                Patient.full_name.ilike(term),
                Doctor.full_name.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Invoice.id.desc()).offset(skip).limit(limit)).all()
    return InvoiceListResponse(
        items=[_to_invoice_out(inv) for inv in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


def get_invoice_for_user(db: Session, invoice_id: int, actor: User) -> InvoiceOut:
    invoice = _load_invoice_or_404(db, invoice_id)
    _assert_invoice_access(actor, invoice)
    return _to_invoice_out(invoice)


def update_invoice_status(
    db: Session,
    invoice_id: int,
    new_status: InvoiceStatus,
    actor: User,
) -> InvoiceOut:
    invoice = _load_invoice_or_404(db, invoice_id)
    invoice.status = new_status
    log_audit_event(
        db,
        user_id=actor.id,
        action="INVOICE_STATUS_UPDATED",
        resource_type="invoice",
        resource_id=invoice.id,
        details={"status": new_status.value},
    )
    db.commit()
    return _to_invoice_out(_load_invoice_or_404(db, invoice.id))


def record_simulated_payment(db: Session, payload: PaymentCreate, actor: User) -> PaymentOut:
    invoice = _load_invoice_or_404(db, payload.invoice_id)
    if actor.role == UserRole.PATIENT and invoice.patient.user_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only pay their own invoices.",
        )
    if actor.role == UserRole.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators or the billed patient can record payments.",
        )
    if invoice.status == InvoiceStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot record a payment for a cancelled invoice.",
        )
    if invoice.status == InvoiceStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invoice has already been paid in full.",
        )

    already_paid = _paid_total_for_invoice(invoice)
    remaining = max(invoice.total_amount - already_paid, Decimal("0.00"))
    amount_to_pay = (
        payload.amount_paid.quantize(Decimal("0.01"))
        if payload.amount_paid is not None
        else remaining
    )
    if amount_to_pay <= Decimal("0.00"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment amount must be greater than zero.",
        )
    if amount_to_pay > remaining:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment exceeds remaining balance ({remaining}).",
        )

    payment = Payment(
        payment_reference=f"PAY-SIM-{uuid.uuid4().hex[:8].upper()}",
        invoice_id=invoice.id,
        amount_paid=amount_to_pay,
        payment_method=payload.payment_method,
        status=PaymentStatus.PAID,
        paid_at=datetime.now(timezone.utc),
        notes=payload.notes or "Simulated demonstration payment.",
    )
    db.add(payment)
    db.flush()

    if already_paid + amount_to_pay >= invoice.total_amount:
        invoice.status = InvoiceStatus.PAID

    log_audit_event(
        db,
        user_id=actor.id,
        action="SIMULATED_PAYMENT_RECORDED",
        resource_type="payment",
        resource_id=payment.id,
        details={
            "invoice_id": invoice.id,
            "payment_reference": payment.payment_reference,
            "amount_paid": str(amount_to_pay),
            "invoice_status": invoice.status.value,
        },
    )
    db.commit()

    refreshed = db.scalar(
        select(Payment)
        .options(selectinload(Payment.invoice).selectinload(Invoice.patient))
        .where(Payment.id == payment.id)
    )
    assert refreshed is not None
    return _to_payment_out(refreshed)


def list_payments(
    db: Session,
    actor: User,
    *,
    invoice_id: int | None = None,
    payment_status: PaymentStatus | None = None,
    skip: int = 0,
    limit: int = 20,
) -> PaymentListResponse:
    stmt = (
        select(Payment)
        .join(Invoice, Payment.invoice_id == Invoice.id)
        .join(Patient, Invoice.patient_id == Patient.id)
        .join(Appointment, Invoice.appointment_id == Appointment.id)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .options(selectinload(Payment.invoice).selectinload(Invoice.patient))
    )

    if actor.role == UserRole.PATIENT:
        stmt = stmt.where(Patient.user_id == actor.id)
    elif actor.role == UserRole.DOCTOR:
        stmt = stmt.where(Doctor.user_id == actor.id)

    if invoice_id is not None:
        stmt = stmt.where(Payment.invoice_id == invoice_id)
    if payment_status is not None:
        stmt = stmt.where(Payment.status == payment_status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Payment.id.desc()).offset(skip).limit(limit)).all()
    return PaymentListResponse(
        items=[_to_payment_out(p) for p in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


def get_billing_summary(db: Session, actor: User) -> BillingSummaryResponse:
    stmt = (
        select(Invoice)
        .join(Patient, Invoice.patient_id == Patient.id)
        .join(Appointment, Invoice.appointment_id == Appointment.id)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
    )
    if actor.role == UserRole.PATIENT:
        stmt = stmt.where(Patient.user_id == actor.id)
    elif actor.role == UserRole.DOCTOR:
        stmt = stmt.where(Doctor.user_id == actor.id)

    invoices = db.scalars(stmt).all()
    paid = sum((i.total_amount for i in invoices if i.status == InvoiceStatus.PAID), Decimal("0.00"))
    pending = sum(
        (i.total_amount for i in invoices if i.status == InvoiceStatus.PENDING), Decimal("0.00")
    )
    cancelled = sum(
        (i.total_amount for i in invoices if i.status == InvoiceStatus.CANCELLED), Decimal("0.00")
    )
    total_billed = paid + pending

    return BillingSummaryResponse(
        total_billed=total_billed.quantize(Decimal("0.01")),
        paid_amount=paid.quantize(Decimal("0.01")),
        pending_amount=pending.quantize(Decimal("0.01")),
        cancelled_amount=cancelled.quantize(Decimal("0.01")),
        total_invoices=len(invoices),
        paid_count=sum(1 for i in invoices if i.status == InvoiceStatus.PAID),
        pending_count=sum(1 for i in invoices if i.status == InvoiceStatus.PENDING),
        cancelled_count=sum(1 for i in invoices if i.status == InvoiceStatus.CANCELLED),
    )
