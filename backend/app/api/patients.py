"""Patient management REST endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models import User, UserRole
from app.schemas.patient import (
    PatientAppointmentItem,
    PatientCreate,
    PatientListResponse,
    PatientOut,
    PatientUpdate,
)
from app.services.patient_service import (
    create_patient,
    deactivate_patient,
    get_own_patient_profile,
    get_patient_appointment_history,
    get_patient_for_user,
    list_patients,
    update_patient,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.post(
    "",
    response_model=PatientOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new patient record (Admin only)",
)
def add_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> PatientOut:
    return create_patient(db, payload, actor=current_user)


@router.get(
    "",
    response_model=PatientListResponse,
    summary="List and search patients (Admin and Doctor only)",
)
def get_patients(
    search: str | None = Query(default=None, max_length=120),
    include_inactive: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.DOCTOR)),
) -> PatientListResponse:
    return list_patients(
        db,
        search=search,
        include_inactive=include_inactive,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/me",
    response_model=PatientOut,
    summary="Get the authenticated patient's own profile",
)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientOut:
    return get_own_patient_profile(db, current_user)


@router.get(
    "/{patient_id}",
    response_model=PatientOut,
    summary="View a patient profile (Admin, Doctor, or owning Patient)",
)
def get_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientOut:
    return get_patient_for_user(db, patient_id, current_user)


@router.put(
    "/{patient_id}",
    response_model=PatientOut,
    summary="Update a patient profile (Admin or owning Patient)",
)
def edit_patient(
    patient_id: int,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientOut:
    return update_patient(db, patient_id, payload, actor=current_user)


@router.delete(
    "/{patient_id}",
    response_model=PatientOut,
    summary="Deactivate (soft-delete) a patient (Admin only)",
)
def delete_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> PatientOut:
    return deactivate_patient(db, patient_id, actor=current_user)


@router.get(
    "/{patient_id}/appointments",
    response_model=list[PatientAppointmentItem],
    summary="View appointment history for a patient (Admin, Doctor, or owning Patient)",
)
def patient_appointments(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PatientAppointmentItem]:
    return get_patient_appointment_history(db, patient_id, current_user)
