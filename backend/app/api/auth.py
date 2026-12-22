"""Authentication endpoints: registration, login, OAuth2 token, profile, logout."""

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    PatientRegisterRequest,
    TokenResponse,
    UserSummary,
)
from app.services.audit import log_audit_event
from app.services.auth_service import (
    authenticate_user,
    build_user_summary,
    issue_token_response,
    register_patient,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient account",
)
def register(payload: PatientRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return register_patient(db, payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in with email and password (Admin, Doctor, or Patient)",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = authenticate_user(db, email=payload.email, password=payload.password)
    return issue_token_response(user)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2 password-flow login for Swagger UI Authorize",
)
def oauth2_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = authenticate_user(db, email=form_data.username, password=form_data.password)
    return issue_token_response(user)


@router.get(
    "/me",
    response_model=UserSummary,
    summary="Get the currently authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return build_user_summary(current_user)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Record logout event (stateless JWT — discard token client-side)",
)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    log_audit_event(
        db,
        user_id=current_user.id,
        action="LOGOUT",
        resource_type="auth",
        resource_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message="Logged out successfully. Please remove the access token client-side.")
