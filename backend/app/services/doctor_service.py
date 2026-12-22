"""Doctor management, weekly availability, and privacy-aware schedule logic."""

import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.models import Appointment, AppointmentStatus, Doctor, DoctorAvailability, User, UserRole
from app.schemas.doctor import (
    DoctorAvailabilityBase,
    DoctorCreate,
    DoctorListResponse,
    DoctorScheduleAppointmentItem,
    DoctorScheduleResponse,
    DoctorUpdate,
)
from app.services.audit import log_audit_event


def _generate_doctor_code() -> str:
    return f"DOC-{uuid.uuid4().hex[:8].upper()}"


def get_doctor_or_404(db: Session, doctor_id: int) -> Doctor:
    doctor = db.scalar(
        select(Doctor)
        .options(selectinload(Doctor.availability_slots))
        .where(Doctor.id == doctor_id)
    )
    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found.",
        )
    return doctor


def create_doctor(db: Session, payload: DoctorCreate, actor: User) -> Doctor:
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(Doctor).where(Doctor.email == normalized_email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A doctor with this email already exists.",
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
            role=UserRole.DOCTOR,
            is_active=True,
        )
        db.add(user)
        db.flush()
        linked_user_id = user.id

    doctor = Doctor(
        doctor_code=_generate_doctor_code(),
        user_id=linked_user_id,
        full_name=payload.full_name.strip(),
        specialization=payload.specialization.strip(),
        email=normalized_email,
        phone=payload.phone.strip(),
        consultation_fee=payload.consultation_fee,
        experience_years=payload.experience_years,
        bio=payload.bio.strip() if payload.bio else None,
        is_active=True,
    )
    db.add(doctor)
    db.flush()

    for slot in payload.availability_slots:
        db.add(
            DoctorAvailability(
                doctor_id=doctor.id,
                day_of_week=slot.day_of_week,
                start_time=slot.start_time,
                end_time=slot.end_time,
                slot_duration_minutes=slot.slot_duration_minutes,
                is_available=slot.is_available,
            )
        )

    log_audit_event(
        db,
        user_id=actor.id,
        action="DOCTOR_CREATED",
        resource_type="doctor",
        resource_id=doctor.id,
        details={"doctor_code": doctor.doctor_code, "specialization": doctor.specialization},
    )
    db.commit()
    return get_doctor_or_404(db, doctor.id)


def list_doctors(
    db: Session,
    *,
    search: str | None = None,
    specialization: str | None = None,
    include_inactive: bool = False,
    skip: int = 0,
    limit: int = 20,
) -> DoctorListResponse:
    stmt = select(Doctor).options(selectinload(Doctor.availability_slots))
    if not include_inactive:
        stmt = stmt.where(Doctor.is_active.is_(True))
    if specialization:
        stmt = stmt.where(Doctor.specialization.ilike(f"%{specialization.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Doctor.full_name.ilike(term),
                Doctor.specialization.ilike(term),
                Doctor.doctor_code.ilike(term),
                Doctor.email.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(db.scalars(stmt.order_by(Doctor.full_name.asc()).offset(skip).limit(limit)).all())
    return DoctorListResponse(items=items, total=total, skip=skip, limit=limit)


def update_doctor(
    db: Session,
    doctor_id: int,
    payload: DoctorUpdate,
    actor: User,
) -> Doctor:
    doctor = get_doctor_or_404(db, doctor_id)

    is_admin = actor.role == UserRole.ADMIN
    is_owner = actor.role == UserRole.DOCTOR and doctor.user_id == actor.id
    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update this doctor profile.",
        )

    updates = payload.model_dump(exclude_unset=True)
    admin_only_fields = {"is_active", "consultation_fee", "specialization"}
    if not is_admin and (admin_only_fields & set(updates.keys())):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can modify status, specialization, or consultation fee.",
        )

    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(doctor, field, value)

    if "full_name" in updates and doctor.user_id:
        user = db.get(User, doctor.user_id)
        if user:
            user.full_name = doctor.full_name

    if "is_active" in updates and doctor.user_id:
        user = db.get(User, doctor.user_id)
        if user:
            user.is_active = doctor.is_active

    log_audit_event(
        db,
        user_id=actor.id,
        action="DOCTOR_UPDATED",
        resource_type="doctor",
        resource_id=doctor.id,
        details={"fields": sorted(updates.keys())},
    )
    db.commit()
    return get_doctor_or_404(db, doctor.id)


def deactivate_doctor(db: Session, doctor_id: int, actor: User) -> Doctor:
    doctor = get_doctor_or_404(db, doctor_id)
    doctor.is_active = False
    if doctor.user_id:
        user = db.get(User, doctor.user_id)
        if user:
            user.is_active = False

    log_audit_event(
        db,
        user_id=actor.id,
        action="DOCTOR_DEACTIVATED",
        resource_type="doctor",
        resource_id=doctor.id,
    )
    db.commit()
    return get_doctor_or_404(db, doctor.id)


def replace_doctor_availability(
    db: Session,
    doctor_id: int,
    slots: list[DoctorAvailabilityBase],
    actor: User,
) -> Doctor:
    doctor = get_doctor_or_404(db, doctor_id)

    is_admin = actor.role == UserRole.ADMIN
    is_owner = actor.role == UserRole.DOCTOR and doctor.user_id == actor.id
    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify this doctor's availability.",
        )

    doctor.availability_slots.clear()
    db.flush()

    for slot in slots:
        doctor.availability_slots.append(
            DoctorAvailability(
                doctor_id=doctor.id,
                day_of_week=slot.day_of_week,
                start_time=slot.start_time,
                end_time=slot.end_time,
                slot_duration_minutes=slot.slot_duration_minutes,
                is_available=slot.is_available,
            )
        )

    log_audit_event(
        db,
        user_id=actor.id,
        action="DOCTOR_AVAILABILITY_UPDATED",
        resource_type="doctor",
        resource_id=doctor.id,
        details={"slot_count": len(slots)},
    )
    db.commit()
    return get_doctor_or_404(db, doctor.id)


def get_doctor_schedule(
    db: Session,
    doctor_id: int,
    current_user: User,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> DoctorScheduleResponse:
    doctor = get_doctor_or_404(db, doctor_id)
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.patient))
        .where(
            Appointment.doctor_id == doctor.id,
            Appointment.status != AppointmentStatus.CANCELLED,
        )
    )
    if from_date:
        stmt = stmt.where(Appointment.appointment_date >= from_date)
    if to_date:
        stmt = stmt.where(Appointment.appointment_date <= to_date)

    appointments = db.scalars(
        stmt.order_by(Appointment.appointment_date.asc(), Appointment.start_time.asc())
    ).all()

    show_patient_info = current_user.role in (UserRole.ADMIN, UserRole.DOCTOR)
    schedule_items = [
        DoctorScheduleAppointmentItem(
            appointment_id=appt.id if show_patient_info else None,
            appointment_code=appt.appointment_code if show_patient_info else None,
            appointment_date=appt.appointment_date,
            start_time=appt.start_time,
            end_time=appt.end_time,
            status=appt.status,
            patient_id=appt.patient_id if show_patient_info else None,
            patient_name=appt.patient.full_name if show_patient_info else None,
        )
        for appt in appointments
    ]

    return DoctorScheduleResponse(
        doctor_id=doctor.id,
        doctor_name=doctor.full_name,
        specialization=doctor.specialization,
        availability_slots=doctor.availability_slots,
        appointments=schedule_items,
    )
