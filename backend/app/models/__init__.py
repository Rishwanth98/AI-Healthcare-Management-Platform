"""Export all SQLAlchemy ORM models so Alembic discovers full metadata."""

from app.database.base import Base
from app.models.appointment import Appointment, build_active_slot_key
from app.models.audit_log import AuditLog
from app.models.billing import Invoice, Payment
from app.models.chat import ChatMessage, ChatSession
from app.models.doctor import Doctor, DoctorAvailability
from app.models.enums import (
    AppointmentStatus,
    ChatRole,
    Gender,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    PredictionModelType,
    UserRole,
)
from app.models.patient import Patient
from app.models.prediction_log import PredictionLog
from app.models.user import User

__all__ = [
    "Appointment",
    "AppointmentStatus",
    "AuditLog",
    "Base",
    "ChatMessage",
    "ChatRole",
    "ChatSession",
    "Doctor",
    "DoctorAvailability",
    "Gender",
    "Invoice",
    "InvoiceStatus",
    "Patient",
    "Payment",
    "PaymentMethod",
    "PaymentStatus",
    "PredictionLog",
    "PredictionModelType",
    "User",
    "UserRole",
    "build_active_slot_key",
]
