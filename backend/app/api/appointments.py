"""Appointment management REST endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models import AppointmentStatus, User, UserRole
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreate,
    AppointmentListResponse,
    AppointmentOut,
    AppointmentStatusUpdate,
    AppointmentUpdate,
)
from app.services.appointment_service import (
    book_appointment,
    cancel_appointment,
    get_appointment_for_user,
    list_appointments,
    update_appointment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post(
    "",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Book a new appointment (prevents double-booking)",
)
def create_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return book_appointment(db, payload, actor=current_user)


@router.get(
    "",
    response_model=AppointmentListResponse,
    summary="List, search, and filter appointments (role-scoped)",
)
def get_appointments(
    doctor_id: int | None = Query(default=None),
    patient_id: int | None = Query(default=None),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    appointment_date: date | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentListResponse:
    return list_appointments(
        db,
        actor=current_user,
        doctor_id=doctor_id,
        patient_id=patient_id,
        appt_status=status_filter,
        appointment_date=appointment_date,
        from_date=from_date,
        to_date=to_date,
        search=search,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{appointment_id}",
    response_model=AppointmentOut,
    summary="View a single appointment (ownership-enforced)",
)
def get_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return get_appointment_for_user(db, appointment_id, actor=current_user)


@router.put(
    "/{appointment_id}",
    response_model=AppointmentOut,
    summary="Update or reschedule an appointment",
)
def edit_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return update_appointment(db, appointment_id, payload, actor=current_user)


@router.patch(
    "/{appointment_id}/status",
    response_model=AppointmentOut,
    summary="Update appointment status (Admin and Doctor only)",
)
def change_status(
    appointment_id: int,
    payload: AppointmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.DOCTOR)),
) -> AppointmentOut:
    return update_appointment(
        db,
        appointment_id,
        AppointmentUpdate(
            status=payload.status,
            cancellation_reason=payload.cancellation_reason,
            notes=payload.notes,
        ),
        actor=current_user,
    )


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentOut,
    summary="Cancel an appointment and free the time slot",
)
def cancel_appointment_post(
    appointment_id: int,
    payload: AppointmentCancelRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    reason = payload.cancellation_reason if payload else "Cancelled by user"
    return cancel_appointment(db, appointment_id, actor=current_user, reason=reason)


@router.delete(
    "/{appointment_id}",
    response_model=AppointmentOut,
    summary="Cancel an appointment (REST DELETE alias, frees time slot)",
)
def delete_appointment(
    appointment_id: int,
    reason: str = Query(default="Cancelled via API", max_length=255),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentOut:
    return cancel_appointment(db, appointment_id, actor=current_user, reason=reason)
