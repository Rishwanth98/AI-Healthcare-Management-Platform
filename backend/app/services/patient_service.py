"""Patient management business logic with ownership and audit controls."""

import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.models import Appointment, Patient, User, UserRole
from app.schemas.patient import (
    PatientAppointmentItem,
    PatientCreate,
    PatientListResponse,
    PatientUpdate,
)
from app.services.audit import log_audit_event


def _generate_patient_code() -> str:
    return f"PAT-{uuid.uuid4().hex[:8].upper()}"


def _assert_patient_read_access(current_user: User, patient: Patient) -> None:
    if current_user.role in (UserRole.ADMIN, UserRole.DOCTOR):
        return
    if current_user.role == UserRole.PATIENT and patient.user_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access this patient record.",
    )


def get_patient_or_404(db: Session, patient_id: int) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )
    return patient


def create_patient(db: Session, payload: PatientCreate, actor: User) -> Patient:
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(Patient).where(Patient.email == normalized_email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A patient with this email already exists.",
        )

    linked_user_id: int | None = None
    if payload.password:
        if db.scalar(select(User).where(User.email == normalized_email)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user account with this email already exists.",
            )
        user = User(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(payload.password),
            role=UserRole.PATIENT,
            is_active=True,
        )
        db.add(user)
        db.flush()
        linked_user_id = user.id

    patient = Patient(
        patient_code=_generate_patient_code(),
        user_id=linked_user_id,
        full_name=payload.full_name.strip(),
        age=payload.age,
        gender=payload.gender,
        email=normalized_email,
        phone=payload.phone.strip(),
        address=payload.address.strip(),
        registration_date=payload.registration_date or date.today(),
        is_active=True,
    )
    db.add(patient)
    db.flush()

    log_audit_event(
        db,
        user_id=actor.id,
        action="PATIENT_CREATED",
        resource_type="patient",
        resource_id=patient.id,
        details={"patient_code": patient.patient_code},
    )
    db.commit()
    db.refresh(patient)
    return patient


def list_patients(
    db: Session,
    *,
    search: str | None = None,
    include_inactive: bool = False,
    skip: int = 0,
    limit: int = 20,
) -> PatientListResponse:
    stmt = select(Patient)
    if not include_inactive:
        stmt = stmt.where(Patient.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Patient.full_name.ilike(term),
                Patient.email.ilike(term),
                Patient.patient_code.ilike(term),
                Patient.phone.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(db.scalars(stmt.order_by(Patient.id.desc()).offset(skip).limit(limit)).all())
    return PatientListResponse(items=items, total=total, skip=skip, limit=limit)


def get_patient_for_user(db: Session, patient_id: int, current_user: User) -> Patient:
    patient = get_patient_or_404(db, patient_id)
    _assert_patient_read_access(current_user, patient)
    return patient


def get_own_patient_profile(db: Session, current_user: User) -> Patient:
    if current_user.role != UserRole.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patient accounts have a personal patient profile.",
        )
    patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found.",
        )
    return patient


def update_patient(
    db: Session,
    patient_id: int,
    payload: PatientUpdate,
    actor: User,
) -> Patient:
    patient = get_patient_or_404(db, patient_id)

    is_admin = actor.role == UserRole.ADMIN
    is_owner = actor.role == UserRole.PATIENT and patient.user_id == actor.id
    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update this patient record.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "is_active" in updates and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can change patient active status.",
        )

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(patient, field, value)

    if "full_name" in updates and patient.user_id:
        user = db.get(User, patient.user_id)
        if user:
            user.full_name = patient.full_name

    if "is_active" in updates and patient.user_id:
        user = db.get(User, patient.user_id)
        if user:
            user.is_active = patient.is_active

    log_audit_event(
        db,
        user_id=actor.id,
        action="PATIENT_UPDATED",
        resource_type="patient",
        resource_id=patient.id,
        details={"fields": sorted(updates.keys())},
    )
    db.commit()
    db.refresh(patient)
    return patient


def deactivate_patient(db: Session, patient_id: int, actor: User) -> Patient:
    """Soft-delete (deactivate) a patient while preserving historical records."""
    patient = get_patient_or_404(db, patient_id)
    patient.is_active = False
    if patient.user_id:
        user = db.get(User, patient.user_id)
        if user:
            user.is_active = False

    log_audit_event(
        db,
        user_id=actor.id,
        action="PATIENT_DEACTIVATED",
        resource_type="patient",
        resource_id=patient.id,
    )
    db.commit()
    db.refresh(patient)
    return patient


def get_patient_appointment_history(
    db: Session,
    patient_id: int,
    current_user: User,
) -> list[PatientAppointmentItem]:
    patient = get_patient_or_404(db, patient_id)
    _assert_patient_read_access(current_user, patient)

    appointments = db.scalars(
        select(Appointment)
        .options(selectinload(Appointment.doctor))
        .where(Appointment.patient_id == patient.id)
        .order_by(Appointment.appointment_date.desc(), Appointment.start_time.desc())
    ).all()

    return [
        PatientAppointmentItem(
            id=appt.id,
            appointment_code=appt.appointment_code,
            doctor_id=appt.doctor_id,
            doctor_name=appt.doctor.full_name,
            doctor_specialization=appt.doctor.specialization,
            appointment_date=appt.appointment_date,
            start_time=appt.start_time,
            end_time=appt.end_time,
            status=appt.status,
            reason=appt.reason,
            reminder_sent=appt.reminder_sent,
        )
        for appt in appointments
    ]
