"""Pydantic schemas for Doctor management and availability schedules."""

from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.enums import AppointmentStatus


class DoctorAvailabilityBase(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday .. 6=Sunday")
    start_time: time
    end_time: time
    slot_duration_minutes: int = Field(default=30, ge=10, le=180)
    is_available: bool = True

    @model_validator(mode="after")
    def validate_times(self) -> "DoctorAvailabilityBase":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class DoctorAvailabilityOut(DoctorAvailabilityBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class DoctorAvailabilityReplaceRequest(BaseModel):
    slots: list[DoctorAvailabilityBase]


class DoctorCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    specialization: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=30)
    consultation_fee: Decimal = Field(default=Decimal("500.00"), ge=0, max_digits=10, decimal_places=2)
    experience_years: int = Field(default=1, ge=0, le=70)
    bio: str | None = Field(default=None, max_length=2000)
    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Optional login password to create a linked Doctor user account.",
    )
    availability_slots: list[DoctorAvailabilityBase] = Field(default_factory=list)


class DoctorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    specialization: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    consultation_fee: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    experience_years: int | None = Field(default=None, ge=0, le=70)
    bio: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_code: str
    user_id: int | None
    full_name: str
    specialization: str
    email: EmailStr
    phone: str
    consultation_fee: Decimal
    experience_years: int
    bio: str | None
    is_active: bool
    availability_slots: list[DoctorAvailabilityOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DoctorListResponse(BaseModel):
    items: list[DoctorOut]
    total: int
    skip: int
    limit: int


class DoctorScheduleAppointmentItem(BaseModel):
    """Privacy-aware schedule slot (patient fields omitted when requester is a patient)."""

    appointment_id: int | None = None
    appointment_code: str | None = None
    appointment_date: date
    start_time: time
    end_time: time
    status: AppointmentStatus
    patient_id: int | None = None
    patient_name: str | None = None


class DoctorScheduleResponse(BaseModel):
    doctor_id: int
    doctor_name: str
    specialization: str
    availability_slots: list[DoctorAvailabilityOut]
    appointments: list[DoctorScheduleAppointmentItem]
