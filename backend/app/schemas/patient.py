"""Pydantic schemas for Patient management."""

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import AppointmentStatus, Gender


class PatientCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    age: int = Field(..., ge=0, le=125)
    gender: Gender
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=30)
    address: str = Field(..., min_length=5, max_length=500)
    registration_date: date | None = None
    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Optional login password to create a linked Patient user account.",
    )


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    age: int | None = Field(default=None, ge=0, le=125)
    gender: Gender | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    address: str | None = Field(default=None, min_length=5, max_length=500)
    is_active: bool | None = None


class PatientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_code: str
    user_id: int | None
    full_name: str
    age: int
    gender: Gender
    email: EmailStr
    phone: str
    address: str
    registration_date: date
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PatientListResponse(BaseModel):
    items: list[PatientOut]
    total: int
    skip: int
    limit: int


class PatientAppointmentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_code: str
    doctor_id: int
    doctor_name: str
    doctor_specialization: str
    appointment_date: date
    start_time: time
    end_time: time
    status: AppointmentStatus
    reason: str
    reminder_sent: bool
