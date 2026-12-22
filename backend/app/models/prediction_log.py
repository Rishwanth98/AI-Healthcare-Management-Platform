"""Machine learning prediction audit/history log model."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Enum as SAEnum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.enums import PredictionModelType

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.patient import Patient
    from app.models.user import User


class PredictionLog(Base, TimestampMixin):
    __tablename__ = "prediction_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_type: Mapped[PredictionModelType] = mapped_column(
        SAEnum(PredictionModelType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    requested_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    input_features: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    predicted_label: Mapped[str] = mapped_column(String(64), nullable=False)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, default="1.0.0")
    explanation: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    requested_by: Mapped["User | None"] = relationship(back_populates="prediction_logs")
    patient: Mapped["Patient | None"] = relationship(back_populates="prediction_logs")
    appointment: Mapped["Appointment | None"] = relationship(back_populates="prediction_logs")
