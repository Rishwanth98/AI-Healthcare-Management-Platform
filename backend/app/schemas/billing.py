"""Pydantic schemas for Billing, Invoices, and Simulated Payments."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import InvoiceStatus, PaymentMethod, PaymentStatus


class InvoiceCreate(BaseModel):
    appointment_id: int
    amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
        description="Defaults to the doctor's consultation fee when omitted.",
    )
    tax_rate: Decimal = Field(
        default=Decimal("0.05"),
        ge=0,
        le=Decimal("0.50"),
        description="Fractional tax rate (e.g. 0.05 = 5%).",
    )
    due_date: date | None = None
    description: str | None = Field(default=None, max_length=500)


class InvoiceStatusUpdate(BaseModel):
    status: InvoiceStatus


class PaymentCreate(BaseModel):
    invoice_id: int
    amount_paid: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
        description="Defaults to the remaining invoice balance when omitted.",
    )
    payment_method: PaymentMethod = PaymentMethod.SIMULATED_CARD
    notes: str | None = Field(default="Simulated demonstration payment.", max_length=255)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_reference: str
    invoice_id: int
    invoice_number: str
    patient_name: str
    amount_paid: Decimal
    payment_method: PaymentMethod
    status: PaymentStatus
    paid_at: datetime | None
    notes: str | None
    created_at: datetime


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    appointment_id: int
    appointment_code: str
    patient_id: int
    patient_name: str
    doctor_name: str
    amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    status: InvoiceStatus
    issued_date: date
    due_date: date | None
    description: str | None
    payments: list[PaymentOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class InvoiceListResponse(BaseModel):
    items: list[InvoiceOut]
    total: int
    skip: int
    limit: int


class PaymentListResponse(BaseModel):
    items: list[PaymentOut]
    total: int
    skip: int
    limit: int


class BillingSummaryResponse(BaseModel):
    total_billed: Decimal
    paid_amount: Decimal
    pending_amount: Decimal
    cancelled_amount: Decimal
    total_invoices: int
    paid_count: int
    pending_count: int
    cancelled_count: int
