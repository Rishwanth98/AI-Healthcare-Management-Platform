"""User authentication model."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.chat import ChatSession
    from app.models.doctor import Doctor
    from app.models.patient import Patient
    from app.models.prediction_log import PredictionLog


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, native_enum=False, length=20),
        nullable=False,
        index=True,
        default=UserRole.PATIENT,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # One-to-one role profiles
    patient_profile: Mapped["Patient | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    doctor_profile: Mapped["Doctor | None"] = relationship(
        back_populates="user",
        uselist=False,
    )

    # Activity relationships
    prediction_logs: Mapped[list["PredictionLog"]] = relationship(back_populates="requested_by")
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="user")
