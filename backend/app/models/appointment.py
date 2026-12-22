"""Appointment model with race-safe double-booking guard."""

from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.enums import AppointmentStatus

if TYPE_CHECKING:
    from app.models.billing import Invoice
    from app.models.doctor import Doctor
    from app.models.patient import Patient
    from app.models.prediction_log import PredictionLog


def build_active_slot_key(doctor_id: int, appointment_date: date, start_time: time) -> str:
    """Build deterministic unique key for an occupied doctor time slot."""
    return f"{doctor_id}:{appointment_date.isoformat()}:{start_time.strftime('%H:%M')}"


class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        Index("ix_appointments_doctor_date_time", "doctor_id", "appointment_date", "start_time"),
        Index("ix_appointments_patient_date", "patient_id", "appointment_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    appointment_code: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        SAEnum(AppointmentStatus, native_enum=False, length=20),
        nullable=False,
        default=AppointmentStatus.SCHEDULED,
        index=True,
    )
    # Non-null only while the slot is occupied (scheduled/completed/no_show).
    # Set to NULL when cancelled so the slot can be safely rebooked.
    active_slot_key: Mapped[str | None] = mapped_column(
        String(64),
        unique=True,
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reminder_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="appointments")
    doctor: Mapped["Doctor"] = relationship(back_populates="appointments")
    invoice: Mapped["Invoice | None"] = relationship(back_populates="appointment", uselist=False)
    prediction_logs: Mapped[list["PredictionLog"]] = relationship(back_populates="appointment")
