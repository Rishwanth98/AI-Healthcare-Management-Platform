"""Appointment booking, double-booking prevention, filtering, and cancellation service."""

import uuid
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Appointment,
    AppointmentStatus,
    Doctor,
    Patient,
    User,
    UserRole,
    build_active_slot_key,
)
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentListResponse,
    AppointmentOut,
    AppointmentUpdate,
)
from app.services.audit import log_audit_event


def _generate_appointment_code() -> str:
    return f"APT-{uuid.uuid4().hex[:8].upper()}"


def _compute_end_time(appt_date: date, start_t: time, duration_minutes: int) -> time:
    return (datetime.combine(appt_date, start_t) + timedelta(minutes=duration_minutes)).time()


def _to_appointment_out(appt: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=appt.id,
        appointment_code=appt.appointment_code,
        patient_id=appt.patient_id,
        patient_name=appt.patient.full_name,
        doctor_id=appt.doctor_id,
        doctor_name=appt.doctor.full_name,
        doctor_specialization=appt.doctor.specialization,
        appointment_date=appt.appointment_date,
        start_time=appt.start_time,
        end_time=appt.end_time,
        status=appt.status,
        reason=appt.reason,
        notes=appt.notes,
        reminder_sent=appt.reminder_sent,
        cancellation_reason=appt.cancellation_reason,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


def _get_appointment_with_relations(db: Session, appointment_id: int) -> Appointment:
    appt = db.scalar(
        select(Appointment)
        .options(selectinload(Appointment.patient), selectinload(Appointment.doctor))
        .where(Appointment.id == appointment_id)
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    return appt


def _assert_appointment_access(user: User, appt: Appointment) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.DOCTOR and appt.doctor.user_id == user.id:
        return
    if user.role == UserRole.PATIENT and appt.patient.user_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access this appointment.",
    )


def _check_doctor_availability(
    doctor: Doctor,
    appt_date: date,
    start_t: time,
    end_t: time,
) -> None:
    """Validate slot against doctor's weekly schedule when availability windows exist."""
    if not doctor.availability_slots:
        return
    weekday = appt_date.weekday()
    matching = [
        slot
        for slot in doctor.availability_slots
        if slot.is_available
        and slot.day_of_week == weekday
        and slot.start_time <= start_t
        and end_t <= slot.end_time
    ]
    if not matching:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected time slot is outside the doctor's available schedule.",
        )


def book_appointment(
    db: Session,
    payload: AppointmentCreate,
    actor: User,
    *,
    source: str = "api",
) -> AppointmentOut:
    # Resolve patient with strict ownership enforcement
    if actor.role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == actor.id))
        if own_patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No linked patient profile found for this account.",
            )
        if payload.patient_id is not None and payload.patient_id != own_patient.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only book appointments for themselves.",
            )
        patient = own_patient
    else:
        if payload.patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="patient_id is required when booking as Admin or Doctor.",
            )
        patient = db.get(Patient, payload.patient_id)
        if patient is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    if not patient.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment for an inactive patient.",
        )

    doctor = db.scalar(
        select(Doctor)
        .options(selectinload(Doctor.availability_slots))
        .where(Doctor.id == payload.doctor_id)
    )
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")
    if not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected doctor is not currently active.",
        )

    end_t = _compute_end_time(payload.appointment_date, payload.start_time, payload.duration_minutes)
    if end_t <= payload.start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Appointment duration crosses midnight; please pick an earlier slot.",
        )

    _check_doctor_availability(doctor, payload.appointment_date, payload.start_time, end_t)

    slot_key = build_active_slot_key(doctor.id, payload.appointment_date, payload.start_time)
    existing_slot = db.scalar(select(Appointment).where(Appointment.active_slot_key == slot_key))
    if existing_slot is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This doctor already has an appointment booked at the selected date and time.",
        )

    appt = Appointment(
        appointment_code=_generate_appointment_code(),
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
        end_time=end_t,
        status=AppointmentStatus.SCHEDULED,
        active_slot_key=slot_key,
        reason=payload.reason.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        reminder_sent=payload.reminder_sent,
    )
    db.add(appt)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This doctor already has an appointment booked at the selected date and time.",
        )

    log_audit_event(
        db,
        user_id=actor.id,
        action="APPOINTMENT_BOOKED",
        resource_type="appointment",
        resource_id=appt.id,
        source=source,
        details={
            "appointment_code": appt.appointment_code,
            "doctor_id": doctor.id,
            "patient_id": patient.id,
            "date": payload.appointment_date.isoformat(),
            "start_time": payload.start_time.strftime("%H:%M"),
        },
    )
    db.commit()
    return _to_appointment_out(_get_appointment_with_relations(db, appt.id))


def list_appointments(
    db: Session,
    actor: User,
    *,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    appt_status: AppointmentStatus | None = None,
    appointment_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> AppointmentListResponse:
    stmt = (
        select(Appointment)
        .join(Patient, Appointment.patient_id == Patient.id)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .options(selectinload(Appointment.patient), selectinload(Appointment.doctor))
    )

    if actor.role == UserRole.PATIENT:
        stmt = stmt.where(Patient.user_id == actor.id)
    elif actor.role == UserRole.DOCTOR:
        stmt = stmt.where(Doctor.user_id == actor.id)

    if doctor_id is not None:
        stmt = stmt.where(Appointment.doctor_id == doctor_id)
    if patient_id is not None:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if appt_status is not None:
        stmt = stmt.where(Appointment.status == appt_status)
    if appointment_date is not None:
        stmt = stmt.where(Appointment.appointment_date == appointment_date)
    if from_date is not None:
        stmt = stmt.where(Appointment.appointment_date >= from_date)
    if to_date is not None:
        stmt = stmt.where(Appointment.appointment_date <= to_date)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Appointment.appointment_code.ilike(term),
                Appointment.reason.ilike(term),
                Patient.full_name.ilike(term),
                Doctor.full_name.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Appointment.appointment_date.desc(), Appointment.start_time.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return AppointmentListResponse(
        items=[_to_appointment_out(row) for row in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


def get_appointment_for_user(db: Session, appointment_id: int, actor: User) -> AppointmentOut:
    appt = _get_appointment_with_relations(db, appointment_id)
    _assert_appointment_access(actor, appt)
    return _to_appointment_out(appt)


def update_appointment(
    db: Session,
    appointment_id: int,
    payload: AppointmentUpdate,
    actor: User,
    *,
    source: str = "api",
) -> AppointmentOut:
    appt = _get_appointment_with_relations(db, appointment_id)
    _assert_appointment_access(actor, appt)

    updates = payload.model_dump(exclude_unset=True)
    if actor.role == UserRole.PATIENT:
        if appt.status != AppointmentStatus.SCHEDULED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only scheduled appointments can be modified by a patient.",
            )
        if "status" in updates and updates["status"] != AppointmentStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only cancel their appointments, not set other statuses.",
            )
        if "notes" in updates or "reminder_sent" in updates:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot modify internal appointment notes or reminder flags.",
            )

    new_date = updates.get("appointment_date", appt.appointment_date)
    new_start = updates.get("start_time", appt.start_time)
    duration = updates.get("duration_minutes")
    if duration is None:
        current_delta = datetime.combine(appt.appointment_date, appt.end_time) - datetime.combine(
            appt.appointment_date, appt.start_time
        )
        duration = max(int(current_delta.total_seconds() // 60), 15)
    new_end = _compute_end_time(new_date, new_start, duration)
    new_status = updates.get("status", appt.status)

    schedule_changed = (
        new_date != appt.appointment_date or new_start != appt.start_time or new_end != appt.end_time
    )

    if schedule_changed and new_status != AppointmentStatus.CANCELLED:
        doctor = db.scalar(
            select(Doctor)
            .options(selectinload(Doctor.availability_slots))
            .where(Doctor.id == appt.doctor_id)
        )
        assert doctor is not None
        _check_doctor_availability(doctor, new_date, new_start, new_end)

        candidate_key = build_active_slot_key(appt.doctor_id, new_date, new_start)
        conflict = db.scalar(
            select(Appointment).where(
                Appointment.active_slot_key == candidate_key,
                Appointment.id != appt.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This doctor already has another appointment at the selected time slot.",
            )
        appt.active_slot_key = candidate_key

    appt.appointment_date = new_date
    appt.start_time = new_start
    appt.end_time = new_end
    appt.status = new_status

    if new_status == AppointmentStatus.CANCELLED:
        appt.active_slot_key = None
        if "cancellation_reason" in updates and updates["cancellation_reason"]:
            appt.cancellation_reason = updates["cancellation_reason"].strip()
    elif appt.active_slot_key is None:
        candidate_key = build_active_slot_key(appt.doctor_id, new_date, new_start)
        conflict = db.scalar(
            select(Appointment).where(
                Appointment.active_slot_key == candidate_key,
                Appointment.id != appt.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot reactivate appointment: slot is already booked.",
            )
        appt.active_slot_key = candidate_key

    for field in ("reason", "notes", "reminder_sent"):
        if field in updates:
            val = updates[field]
            setattr(appt, field, val.strip() if isinstance(val, str) else val)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested slot conflicts with an existing appointment.",
        )

    log_audit_event(
        db,
        user_id=actor.id,
        action="APPOINTMENT_UPDATED",
        resource_type="appointment",
        resource_id=appt.id,
        source=source,
        details={"fields": sorted(updates.keys()), "status": appt.status.value},
    )
    db.commit()
    return _to_appointment_out(_get_appointment_with_relations(db, appt.id))


def cancel_appointment(
    db: Session,
    appointment_id: int,
    actor: User,
    *,
    reason: str = "Cancelled by user",
    source: str = "api",
) -> AppointmentOut:
    appt = _get_appointment_with_relations(db, appointment_id)
    _assert_appointment_access(actor, appt)

    if appt.status == AppointmentStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Appointment is already cancelled.",
        )
    if appt.status == AppointmentStatus.COMPLETED and actor.role == UserRole.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Completed appointments cannot be cancelled.",
        )

    appt.status = AppointmentStatus.CANCELLED
    appt.active_slot_key = None
    appt.cancellation_reason = reason.strip()

    log_audit_event(
        db,
        user_id=actor.id,
        action="APPOINTMENT_CANCELLED",
        resource_type="appointment",
        resource_id=appt.id,
        source=source,
        details={"reason": appt.cancellation_reason},
    )
    db.commit()
    return _to_appointment_out(_get_appointment_with_relations(db, appt.id))
