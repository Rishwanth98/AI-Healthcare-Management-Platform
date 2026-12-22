"""Authentication business logic (registration, login, token issuance)."""

import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Patient, User, UserRole
from app.schemas.auth import PatientRegisterRequest, TokenResponse, UserSummary
from app.services.audit import log_audit_event


def _generate_patient_code() -> str:
    return f"PAT-{uuid.uuid4().hex[:8].upper()}"


def build_user_summary(user: User) -> UserSummary:
    """Map a User ORM object (with optional profiles) to a safe UserSummary."""
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        patient_id=user.patient_profile.id if user.patient_profile else None,
        doctor_id=user.doctor_profile.id if user.doctor_profile else None,
        created_at=user.created_at,
    )


def issue_token_response(user: User) -> TokenResponse:
    """Issue a signed JWT TokenResponse for an authenticated user."""
    settings = get_settings()
    token = create_access_token(subject=user.id, role=user.role.value)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        user=build_user_summary(user),
    )


def register_patient(db: Session, payload: PatientRegisterRequest) -> TokenResponse:
    """Create a new User with PATIENT role and its linked Patient profile atomically."""
    normalized_email = payload.email.lower().strip()

    existing_user = db.scalar(select(User).where(User.email == normalized_email))
    existing_patient = db.scalar(select(Patient).where(Patient.email == normalized_email))
    if existing_user or existing_patient:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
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

    patient = Patient(
        patient_code=_generate_patient_code(),
        user_id=user.id,
        full_name=payload.full_name.strip(),
        age=payload.age,
        gender=payload.gender,
        email=normalized_email,
        phone=payload.phone.strip(),
        address=payload.address.strip(),
        registration_date=date.today(),
        is_active=True,
    )
    db.add(patient)
    db.flush()

    log_audit_event(
        db,
        user_id=user.id,
        action="PATIENT_REGISTERED",
        resource_type="patient",
        resource_id=patient.id,
        details={"email": normalized_email, "patient_code": patient.patient_code},
    )
    db.commit()

    refreshed = db.scalar(
        select(User)
        .options(selectinload(User.patient_profile), selectinload(User.doctor_profile))
        .where(User.id == user.id)
    )
    assert refreshed is not None
    return issue_token_response(refreshed)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify email/password credentials and return the active User."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User)
        .options(selectinload(User.patient_profile), selectinload(User.doctor_profile))
        .where(User.email == normalized_email)
    )
    if user is None or not verify_password(password, user.hashed_password):
        log_audit_event(
            db,
            user_id=user.id if user else None,
            action="LOGIN_FAILED",
            resource_type="auth",
            details={"email": normalized_email},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    log_audit_event(
        db,
        user_id=user.id,
        action="LOGIN_SUCCESS",
        resource_type="auth",
        resource_id=user.id,
        details={"role": user.role.value},
    )
    db.commit()
    return user
