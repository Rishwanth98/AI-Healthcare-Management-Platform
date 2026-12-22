"""Doctor management, availability, and schedule REST endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models import User, UserRole
from app.schemas.doctor import (
    DoctorAvailabilityReplaceRequest,
    DoctorCreate,
    DoctorListResponse,
    DoctorOut,
    DoctorScheduleResponse,
    DoctorUpdate,
)
from app.services.doctor_service import (
    create_doctor,
    deactivate_doctor,
    get_doctor_or_404,
    get_doctor_schedule,
    list_doctors,
    replace_doctor_availability,
    update_doctor,
)

router = APIRouter(prefix="/doctors", tags=["Doctors"])


@router.post(
    "",
    response_model=DoctorOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new doctor profile (Admin only)",
)
def add_doctor(
    payload: DoctorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> DoctorOut:
    return create_doctor(db, payload, actor=current_user)


@router.get(
    "",
    response_model=DoctorListResponse,
    summary="List and search doctors (any authenticated user)",
)
def get_doctors(
    search: str | None = Query(default=None, max_length=120),
    specialization: str | None = Query(default=None, max_length=120),
    include_inactive: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DoctorListResponse:
    return list_doctors(
        db,
        search=search,
        specialization=specialization,
        include_inactive=include_inactive,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{doctor_id}",
    response_model=DoctorOut,
    summary="View a doctor profile and weekly availability",
)
def get_doctor(
    doctor_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DoctorOut:
    return get_doctor_or_404(db, doctor_id)


@router.put(
    "/{doctor_id}",
    response_model=DoctorOut,
    summary="Update a doctor profile (Admin or owning Doctor)",
)
def edit_doctor(
    doctor_id: int,
    payload: DoctorUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorOut:
    return update_doctor(db, doctor_id, payload, actor=current_user)


@router.delete(
    "/{doctor_id}",
    response_model=DoctorOut,
    summary="Deactivate (soft-delete) a doctor (Admin only)",
)
def delete_doctor(
    doctor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> DoctorOut:
    return deactivate_doctor(db, doctor_id, actor=current_user)


@router.put(
    "/{doctor_id}/availability",
    response_model=DoctorOut,
    summary="Replace a doctor's weekly availability slots (Admin or owning Doctor)",
)
def update_availability(
    doctor_id: int,
    payload: DoctorAvailabilityReplaceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorOut:
    return replace_doctor_availability(db, doctor_id, payload.slots, actor=current_user)


@router.get(
    "/{doctor_id}/schedule",
    response_model=DoctorScheduleResponse,
    summary="View a doctor's availability and booked slots (patient info redacted for patients)",
)
def doctor_schedule(
    doctor_id: int,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorScheduleResponse:
    return get_doctor_schedule(
        db,
        doctor_id,
        current_user,
        from_date=from_date,
        to_date=to_date,
    )
