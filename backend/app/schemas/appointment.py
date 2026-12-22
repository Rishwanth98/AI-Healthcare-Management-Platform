"""Pydantic schemas for Appointment booking, filtering, updates, and cancellation."""

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AppointmentStatus


class AppointmentCreate(BaseModel):
    patient_id: int | None = Field(
        default=None,
        description="Required for Admin/Doctor. Patients default to their own profile.",
    )
    doctor_id: int
    appointment_date: date
    start_time: time
    duration_minutes: int = Field(default=30, ge=15, le=120)
    reason: str = Field(..., min_length=3, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    reminder_sent: bool = False


class AppointmentUpdate(BaseModel):
    appointment_date: date | None = None
    start_time: time | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=120)
    status: AppointmentStatus | None = None
    reason: str | None = Field(default=None, min_length=3, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    reminder_sent: bool | None = None
    cancellation_reason: str | None = Field(default=None, max_length=255)


class AppointmentStatusUpdate(BaseModel):
    status: AppointmentStatus
    cancellation_reason: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)


class AppointmentCancelRequest(BaseModel):
    cancellation_reason: str = Field(default="Cancelled by user", min_length=2, max_length=255)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_code: str
    patient_id: int
    patient_name: str
    doctor_id: int
    doctor_name: str
    doctor_specialization: str
    appointment_date: date
    start_time: time
    end_time: time
    status: AppointmentStatus
    reason: str
    notes: str | None
    reminder_sent: bool
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime


class AppointmentListResponse(BaseModel):
    items: list[AppointmentOut]
    total: int
    skip: int
    limit: int
