"""Pydantic schemas for authentication and user identity responses."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import Gender, UserRole


class PatientRegisterRequest(BaseModel):
    """Self-registration payload for new patients (always assigned role=patient)."""

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    age: int = Field(..., ge=0, le=125)
    gender: Gender
    phone: str = Field(..., min_length=7, max_length=30)
    address: str = Field(..., min_length=5, max_length=500)


class LoginRequest(BaseModel):
    """JSON login payload for Admin, Doctor, and Patient accounts."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserSummary(BaseModel):
    """Safe user representation (never exposes hashed_password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    patient_id: int | None = None
    doctor_id: int | None = None
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response returned after login or registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary


class MessageResponse(BaseModel):
    """Simple confirmation response schema."""

    message: str
