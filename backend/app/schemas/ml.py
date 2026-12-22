"""Pydantic schemas for ML prediction endpoints and evaluation metrics."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PredictionModelType


class FeatureImportanceItem(BaseModel):
    feature: str
    importance: float


class NoShowPredictRequest(BaseModel):
    patient_age: float = Field(..., ge=0, le=125)
    previous_appointment_count: int = Field(default=0, ge=0, le=500)
    previous_no_show_count: int = Field(default=0, ge=0, le=500)
    days_between_booking_and_appointment: int = Field(..., ge=0, le=365)
    appointment_weekday: int = Field(..., ge=0, le=6, description="0=Monday .. 6=Sunday")
    appointment_hour: int = Field(..., ge=0, le=23)
    reminder_sent: bool = True
    patient_id: int | None = None
    appointment_id: int | None = None


class NoShowPredictResponse(BaseModel):
    prediction_id: int
    predicted_label: str
    no_show_probability: float
    attended_probability: float
    risk_band: str
    top_features: list[FeatureImportanceItem]
    model_version: str
    explanation: str
    disclaimer: str


class PatientRiskPredictRequest(BaseModel):
    age: float = Field(..., ge=0, le=125)
    missed_appointments_last_year: int = Field(default=0, ge=0, le=100)
    pending_invoices_count: int = Field(default=0, ge=0, le=100)
    avg_days_since_last_visit: float = Field(..., ge=0, le=3650)
    annual_visits: int = Field(default=1, ge=0, le=200)
    reminder_response_rate: float = Field(..., ge=0.0, le=1.0)
    patient_id: int | None = None


class PatientRiskPredictResponse(BaseModel):
    prediction_id: int
    predicted_category: str
    confidence: float
    class_probabilities: dict[str, float]
    important_features: list[FeatureImportanceItem]
    model_version: str
    disclaimer: str


class PredictionLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    model_type: PredictionModelType
    patient_id: int | None
    appointment_id: int | None
    predicted_label: str
    probability: float
    model_version: str
    input_features: dict[str, Any]
    created_at: datetime


class MLMetricsResponse(BaseModel):
    no_show: dict[str, Any] | None
    patient_risk_demo: dict[str, Any] | None
