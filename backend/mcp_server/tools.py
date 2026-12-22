"""Authorized, validated business handlers for the 7 Healthcare MCP tools.

Security boundaries:
- No unrestricted database or SQL access is ever exposed.
- Every tool validates its arguments with Pydantic models.
- Every tool authenticates the caller via JWT and enforces RBAC & ownership.
- Sensitive write operations (book_appointment, cancel_appointment) require
  explicit confirmation (`confirm=True`).
- All calls return structured JSON-safe dictionaries with safe error messages.
"""

from datetime import date, time
from typing import Any

import jwt
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker, selectinload

from app.core.security import decode_access_token
from app.database.session import SessionLocal
from app.models import AppointmentStatus, User, UserRole
from app.schemas.appointment import AppointmentCreate
from app.schemas.ml import NoShowPredictRequest
from app.services.appointment_service import (
    book_appointment as svc_book_appointment,
    cancel_appointment as svc_cancel_appointment,
    list_appointments as svc_list_appointments,
)
from app.services.audit import log_audit_event
from app.services.billing_service import (
    get_billing_summary as svc_billing_summary,
    get_invoice_for_user as svc_get_invoice,
    list_invoices as svc_list_invoices,
)
from app.services.doctor_service import list_doctors as svc_list_doctors
from app.services.ml_service import predict_no_show as svc_predict_no_show
from app.services.patient_service import (
    get_own_patient_profile,
    get_patient_for_user,
)

# Configurable session factory (overridden only by isolated unit tests)
_session_factory: sessionmaker[Session] = SessionLocal


def set_session_factory(factory: sessionmaker[Session]) -> None:
    """Override the DB session factory used by MCP tool handlers (used in tests)."""
    global _session_factory
    _session_factory = factory


def _get_session() -> Session:
    return _session_factory()


def _error(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def _authenticate(db: Session, auth_token: str) -> User:
    if not auth_token or not auth_token.strip():
        raise PermissionError("Authentication token is required.")
    raw = auth_token.strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    try:
        payload = decode_access_token(raw)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise PermissionError("Invalid or expired authentication token.")

    user = db.scalar(
        select(User)
        .options(selectinload(User.patient_profile), selectinload(User.doctor_profile))
        .where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise PermissionError("Authenticated user account is inactive or missing.")
    return user


# --- Pydantic input schemas ---

class ProfileArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    patient_id: int | None = Field(default=None, ge=1)


class AppointmentsArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    status: AppointmentStatus | None = None
    limit: int = Field(default=10, ge=1, le=50)


class DoctorsArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    specialization: str | None = Field(default=None, max_length=120)
    search: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=10, ge=1, le=50)


class BookArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    doctor_id: int = Field(..., ge=1)
    appointment_date: date
    start_time: time
    reason: str = Field(..., min_length=3, max_length=255)
    patient_id: int | None = Field(default=None, ge=1)
    confirm: bool = False


class CancelArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    appointment_id: int = Field(..., ge=1)
    reason: str = Field(default="Cancelled via MCP tool", min_length=2, max_length=255)
    confirm: bool = False


class InvoiceArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    invoice_id: int | None = Field(default=None, ge=1)
    limit: int = Field(default=5, ge=1, le=25)


class NoShowArgs(BaseModel):
    auth_token: str = Field(..., min_length=1)
    patient_age: float | None = Field(default=None, ge=0, le=125)
    previous_appointment_count: int | None = Field(default=None, ge=0, le=500)
    previous_no_show_count: int | None = Field(default=None, ge=0, le=500)
    days_between_booking_and_appointment: int | None = Field(default=None, ge=0, le=365)
    appointment_weekday: int | None = Field(default=None, ge=0, le=6)
    appointment_hour: int | None = Field(default=None, ge=0, le=23)
    reminder_sent: bool | None = None
    appointment_id: int | None = Field(default=None, ge=1)


# --- Tool implementations ---

def _run_safely(fn_name: str, handler) -> dict[str, Any]:
    db = _get_session()
    try:
        return handler(db)
    except PermissionError as exc:
        return _error("unauthorized", str(exc))
    except ValidationError as exc:
        return _error("validation_error", f"Invalid arguments for {fn_name}: {exc.errors()[0]['msg']}")
    except HTTPException as exc:
        return _error(f"http_{exc.status_code}", str(exc.detail))
    except Exception:
        return _error("internal_error", f"Failed to execute {fn_name} safely.")
    finally:
        db.close()


def execute_get_patient_profile(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = ProfileArgs(**kwargs)
        user = _authenticate(db, args.auth_token)
        if args.patient_id is not None:
            patient = get_patient_for_user(db, args.patient_id, user)
        elif user.role == UserRole.PATIENT:
            patient = get_own_patient_profile(db, user)
        else:
            return {
                "ok": True,
                "tool": "get_patient_profile",
                "data": {
                    "user": {
                        "id": user.id,
                        "full_name": user.full_name,
                        "email": user.email,
                        "role": user.role.value,
                    },
                    "note": "Provide patient_id as Admin/Doctor to inspect a specific patient.",
                },
            }

        log_audit_event(
            db,
            user_id=user.id,
            action="MCP_GET_PATIENT_PROFILE",
            resource_type="patient",
            resource_id=patient.id,
            source="mcp",
        )
        db.commit()
        return {
            "ok": True,
            "tool": "get_patient_profile",
            "data": {
                "patient_id": patient.id,
                "patient_code": patient.patient_code,
                "full_name": patient.full_name,
                "age": patient.age,
                "gender": patient.gender.value,
                "email": patient.email,
                "phone": patient.phone,
                "address": patient.address,
                "registration_date": patient.registration_date.isoformat(),
            },
        }

    return _run_safely("get_patient_profile", _impl)


def execute_get_patient_appointments(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = AppointmentsArgs(**kwargs)
        user = _authenticate(db, args.auth_token)
        res = svc_list_appointments(db, actor=user, appt_status=args.status, limit=args.limit)
        return {
            "ok": True,
            "tool": "get_patient_appointments",
            "data": {
                "total": res.total,
                "appointments": [
                    {
                        "id": a.id,
                        "code": a.appointment_code,
                        "doctor": a.doctor_name,
                        "specialization": a.doctor_specialization,
                        "date": a.appointment_date.isoformat(),
                        "time": a.start_time.strftime("%H:%M"),
                        "status": a.status.value,
                        "reason": a.reason,
                    }
                    for a in res.items
                ],
            },
        }

    return _run_safely("get_patient_appointments", _impl)


def execute_get_available_doctors(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = DoctorsArgs(**kwargs)
        _authenticate(db, args.auth_token)
        res = svc_list_doctors(
            db,
            specialization=args.specialization,
            search=args.search,
            limit=args.limit,
        )
        return {
            "ok": True,
            "tool": "get_available_doctors",
            "data": {
                "total": res.total,
                "doctors": [
                    {
                        "id": d.id,
                        "name": d.full_name,
                        "specialization": d.specialization,
                        "fee": str(d.consultation_fee),
                        "experience_years": d.experience_years,
                    }
                    for d in res.items
                ],
            },
        }

    return _run_safely("get_available_doctors", _impl)


def execute_book_appointment(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = BookArgs(**kwargs)
        user = _authenticate(db, args.auth_token)
        if not args.confirm:
            return {
                "ok": False,
                "requires_confirmation": True,
                "tool": "book_appointment",
                "error": {
                    "code": "confirmation_required",
                    "message": (
                        "Booking requires explicit confirmation. "
                        "Re-invoke with confirm=true after user approval."
                    ),
                },
            }

        booked = svc_book_appointment(
            db,
            AppointmentCreate(
                patient_id=args.patient_id,
                doctor_id=args.doctor_id,
                appointment_date=args.appointment_date,
                start_time=args.start_time,
                reason=args.reason,
            ),
            actor=user,
            source="mcp",
        )
        return {
            "ok": True,
            "tool": "book_appointment",
            "data": {
                "id": booked.id,
                "appointment_code": booked.appointment_code,
                "doctor_name": booked.doctor_name,
                "date": booked.appointment_date.isoformat(),
                "time": booked.start_time.strftime("%H:%M"),
                "status": booked.status.value,
            },
        }

    return _run_safely("book_appointment", _impl)


def execute_cancel_appointment(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = CancelArgs(**kwargs)
        user = _authenticate(db, args.auth_token)
        if not args.confirm:
            return {
                "ok": False,
                "requires_confirmation": True,
                "tool": "cancel_appointment",
                "error": {
                    "code": "confirmation_required",
                    "message": (
                        "Cancellation requires explicit confirmation. "
                        "Re-invoke with confirm=true after user approval."
                    ),
                },
            }

        cancelled = svc_cancel_appointment(
            db,
            args.appointment_id,
            actor=user,
            reason=args.reason,
            source="mcp",
        )
        return {
            "ok": True,
            "tool": "cancel_appointment",
            "data": {
                "id": cancelled.id,
                "appointment_code": cancelled.appointment_code,
                "status": cancelled.status.value,
            },
        }

    return _run_safely("cancel_appointment", _impl)


def execute_get_invoice_details(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = InvoiceArgs(**kwargs)
        user = _authenticate(db, args.auth_token)
        if args.invoice_id is not None:
            inv = svc_get_invoice(db, args.invoice_id, actor=user)
            return {
                "ok": True,
                "tool": "get_invoice_details",
                "data": {
                    "invoice_number": inv.invoice_number,
                    "appointment_code": inv.appointment_code,
                    "patient_name": inv.patient_name,
                    "total_amount": str(inv.total_amount),
                    "paid_amount": str(inv.paid_amount),
                    "status": inv.status.value,
                    "issued_date": inv.issued_date.isoformat(),
                },
            }

        summary = svc_billing_summary(db, actor=user)
        invs = svc_list_invoices(db, actor=user, limit=args.limit)
        return {
            "ok": True,
            "tool": "get_invoice_details",
            "data": {
                "summary": {
                    "total_billed": str(summary.total_billed),
                    "paid_amount": str(summary.paid_amount),
                    "pending_amount": str(summary.pending_amount),
                    "pending_count": summary.pending_count,
                },
                "recent_invoices": [
                    {
                        "id": i.id,
                        "invoice_number": i.invoice_number,
                        "total_amount": str(i.total_amount),
                        "status": i.status.value,
                        "issued_date": i.issued_date.isoformat(),
                    }
                    for i in invs.items
                ],
            },
        }

    return _run_safely("get_invoice_details", _impl)


def execute_get_no_show_prediction(**kwargs: Any) -> dict[str, Any]:
    def _impl(db: Session) -> dict[str, Any]:
        args = NoShowArgs(**kwargs)
        user = _authenticate(db, args.auth_token)

        appts = svc_list_appointments(db, actor=user, limit=20).items
        total = args.previous_appointment_count if args.previous_appointment_count is not None else len(appts)
        no_shows = (
            args.previous_no_show_count
            if args.previous_no_show_count is not None
            else sum(1 for a in appts if a.status == AppointmentStatus.NO_SHOW)
        )
        upcoming = next((a for a in appts if a.status == AppointmentStatus.SCHEDULED), None)
        age = args.patient_age
        if age is None:
            age = float(user.patient_profile.age) if (user.role == UserRole.PATIENT and user.patient_profile) else 35.0

        req = NoShowPredictRequest(
            patient_age=age,
            previous_appointment_count=total,
            previous_no_show_count=min(no_shows, total),
            days_between_booking_and_appointment=args.days_between_booking_and_appointment
            if args.days_between_booking_and_appointment is not None
            else (max((upcoming.appointment_date - date.today()).days, 0) if upcoming else 7),
            appointment_weekday=args.appointment_weekday
            if args.appointment_weekday is not None
            else (upcoming.appointment_date.weekday() if upcoming else 0),
            appointment_hour=args.appointment_hour
            if args.appointment_hour is not None
            else (upcoming.start_time.hour if upcoming else 10),
            reminder_sent=args.reminder_sent
            if args.reminder_sent is not None
            else (upcoming.reminder_sent if upcoming else True),
            appointment_id=args.appointment_id or (upcoming.id if upcoming else None),
        )
        pred = svc_predict_no_show(db, req, actor=user, source="mcp")
        return {
            "ok": True,
            "tool": "get_no_show_prediction",
            "data": pred.model_dump(),
        }

    return _run_safely("get_no_show_prediction", _impl)
