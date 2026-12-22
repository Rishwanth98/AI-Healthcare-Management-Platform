"""Billing REST endpoints: invoices and simulated payment records."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models import InvoiceStatus, PaymentStatus, User, UserRole
from app.schemas.billing import (
    BillingSummaryResponse,
    InvoiceCreate,
    InvoiceListResponse,
    InvoiceOut,
    InvoiceStatusUpdate,
    PaymentCreate,
    PaymentListResponse,
    PaymentOut,
)
from app.services.billing_service import (
    create_invoice,
    get_billing_summary,
    get_invoice_for_user,
    list_invoices,
    list_payments,
    record_simulated_payment,
    update_invoice_status,
)

invoices_router = APIRouter(prefix="/invoices", tags=["Billing"])
payments_router = APIRouter(prefix="/payments", tags=["Billing"])


@invoices_router.post(
    "",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Generate an invoice for an appointment (Admin only)",
)
def generate_invoice(
    payload: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> InvoiceOut:
    return create_invoice(db, payload, actor=current_user)


@invoices_router.get(
    "/summary",
    response_model=BillingSummaryResponse,
    summary="Calculate total, paid, pending, and cancelled billing summary",
)
def billing_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BillingSummaryResponse:
    return get_billing_summary(db, actor=current_user)


@invoices_router.get(
    "",
    response_model=InvoiceListResponse,
    summary="List and filter invoices (role-scoped)",
)
def get_invoices(
    status_filter: InvoiceStatus | None = Query(default=None, alias="status"),
    patient_id: int | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvoiceListResponse:
    return list_invoices(
        db,
        actor=current_user,
        invoice_status=status_filter,
        patient_id=patient_id,
        search=search,
        skip=skip,
        limit=limit,
    )


@invoices_router.get(
    "/{invoice_id}",
    response_model=InvoiceOut,
    summary="View invoice details and linked payments (ownership-enforced)",
)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InvoiceOut:
    return get_invoice_for_user(db, invoice_id, actor=current_user)


@invoices_router.patch(
    "/{invoice_id}/status",
    response_model=InvoiceOut,
    summary="Update invoice status (Admin only)",
)
def patch_invoice_status(
    invoice_id: int,
    payload: InvoiceStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> InvoiceOut:
    return update_invoice_status(db, invoice_id, payload.status, actor=current_user)


@payments_router.post(
    "",
    response_model=PaymentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Record a simulated payment (Admin or owning Patient)",
)
def create_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaymentOut:
    return record_simulated_payment(db, payload, actor=current_user)


@payments_router.get(
    "",
    response_model=PaymentListResponse,
    summary="View simulated payment history (role-scoped)",
)
def get_payments(
    invoice_id: int | None = Query(default=None),
    status_filter: PaymentStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaymentListResponse:
    return list_payments(
        db,
        actor=current_user,
        invoice_id=invoice_id,
        payment_status=status_filter,
        skip=skip,
        limit=limit,
    )
