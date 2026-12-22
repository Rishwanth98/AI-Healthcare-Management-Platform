"""ML inference service loading persisted Joblib Random Forest artifacts."""

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.models import (
    Appointment,
    Patient,
    PredictionLog,
    PredictionModelType,
    User,
    UserRole,
)
from app.schemas.ml import (
    FeatureImportanceItem,
    MLMetricsResponse,
    NoShowPredictRequest,
    NoShowPredictResponse,
    PatientRiskPredictRequest,
    PatientRiskPredictResponse,
)
from app.services.audit import log_audit_event
from ml.training.features import engineer_no_show_features

_MODEL_CACHE: dict[str, dict[str, Any]] = {}
EVAL_DIR = BACKEND_DIR / "ml" / "evaluation"


def _resolve_model_path(configured_path: str) -> Path:
    path = Path(configured_path)
    return path if path.is_absolute() else BACKEND_DIR / path


def _load_artifact(cache_key: str, configured_path: str) -> dict[str, Any]:
    path = _resolve_model_path(configured_path)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Trained ML model artifact not found at {path.name}. "
                "Please run the training script first."
            ),
        )
    if cache_key not in _MODEL_CACHE:
        _MODEL_CACHE[cache_key] = joblib.load(path)
    return _MODEL_CACHE[cache_key]


def _validate_optional_patient_ownership(
    db: Session,
    actor: User,
    patient_id: int | None,
    appointment_id: int | None = None,
) -> tuple[int | None, int | None]:
    resolved_patient_id = patient_id
    if appointment_id is not None:
        appt = db.get(Appointment, appointment_id)
        if appt is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
        if actor.role == UserRole.PATIENT:
            own_patient = db.scalar(select(Patient).where(Patient.user_id == actor.id))
            if own_patient is None or appt.patient_id != own_patient.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Patients can only predict on their own appointments.",
                )
        resolved_patient_id = appt.patient_id

    if resolved_patient_id is not None:
        patient = db.get(Patient, resolved_patient_id)
        if patient is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
        if actor.role == UserRole.PATIENT and patient.user_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only run predictions for their own profile.",
            )
    return resolved_patient_id, appointment_id


def _top_features(pipeline: Any, feature_names: list[str], top_k: int = 5) -> list[FeatureImportanceItem]:
    rf = pipeline.named_steps["classifier"]
    ranked = sorted(
        zip(feature_names, rf.feature_importances_),
        key=lambda item: float(item[1]),
        reverse=True,
    )[:top_k]
    return [FeatureImportanceItem(feature=name, importance=round(float(val), 4)) for name, val in ranked]


def predict_no_show(
    db: Session,
    payload: NoShowPredictRequest,
    actor: User,
    *,
    source: str = "api",
) -> NoShowPredictResponse:
    settings = get_settings()
    resolved_pid, resolved_aid = _validate_optional_patient_ownership(
        db, actor, payload.patient_id, payload.appointment_id
    )
    if payload.previous_no_show_count > payload.previous_appointment_count:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="previous_no_show_count cannot exceed previous_appointment_count.",
        )

    artifact = _load_artifact("no_show", settings.no_show_model_path)
    pipeline = artifact["pipeline"]
    version = str(artifact.get("version", "1.0.0"))

    raw_row = pd.DataFrame(
        [
            {
                "patient_age": payload.patient_age,
                "previous_appointment_count": payload.previous_appointment_count,
                "previous_no_show_count": payload.previous_no_show_count,
                "days_between_booking_and_appointment": payload.days_between_booking_and_appointment,
                "appointment_weekday": payload.appointment_weekday,
                "appointment_hour": payload.appointment_hour,
                "reminder_sent": 1 if payload.reminder_sent else 0,
            }
        ]
    )
    features_df = engineer_no_show_features(raw_row)
    probs = pipeline.predict_proba(features_df)[0]
    no_show_prob = float(probs[1])
    attended_prob = float(probs[0])
    predicted_label = "no_show" if no_show_prob >= 0.5 else "attended"
    risk_band = "high" if no_show_prob >= 0.65 else "moderate" if no_show_prob >= 0.35 else "low"
    top_feats = _top_features(pipeline, artifact["features"])

    log_entry = PredictionLog(
        model_type=PredictionModelType.NO_SHOW,
        requested_by_user_id=actor.id,
        patient_id=resolved_pid,
        appointment_id=resolved_aid,
        input_features=payload.model_dump(exclude={"patient_id", "appointment_id"}),
        predicted_label=predicted_label,
        probability=round(no_show_prob, 4),
        model_version=version,
        explanation={"risk_band": risk_band, "source": source},
    )
    db.add(log_entry)
    db.flush()

    log_audit_event(
        db,
        user_id=actor.id,
        action="ML_NO_SHOW_PREDICTION",
        resource_type="prediction_log",
        resource_id=log_entry.id,
        source=source,
        details={"predicted_label": predicted_label, "probability": round(no_show_prob, 4)},
    )
    db.commit()

    return NoShowPredictResponse(
        prediction_id=log_entry.id,
        predicted_label=predicted_label,
        no_show_probability=round(no_show_prob, 4),
        attended_probability=round(attended_prob, 4),
        risk_band=risk_band,
        top_features=top_feats,
        model_version=version,
        explanation=(
            f"Estimated {no_show_prob * 100:.1f}% probability of missing this appointment "
            f"({risk_band} likelihood band). This is a statistical estimate, not a certainty."
        ),
        disclaimer=(
            "This prediction is generated by a synthetic Random Forest demonstration model "
            "and represents an estimate only, not a guarantee of attendance."
        ),
    )


def predict_patient_risk_demo(
    db: Session,
    payload: PatientRiskPredictRequest,
    actor: User,
) -> PatientRiskPredictResponse:
    settings = get_settings()
    resolved_pid, _ = _validate_optional_patient_ownership(db, actor, payload.patient_id)

    artifact = _load_artifact("patient_risk", settings.patient_risk_model_path)
    pipeline = artifact["pipeline"]
    version = str(artifact.get("version", "1.0.0"))
    features = artifact["features"]

    row = pd.DataFrame([payload.model_dump(exclude={"patient_id"})])[features]
    probs = pipeline.predict_proba(row)[0]
    classes = list(pipeline.named_steps["classifier"].classes_)
    class_probs = {str(cls): round(float(p), 4) for cls, p in zip(classes, probs)}
    best_idx = int(probs.argmax())
    predicted_category = str(classes[best_idx])
    confidence = float(probs[best_idx])
    important = _top_features(pipeline, features, top_k=6)

    log_entry = PredictionLog(
        model_type=PredictionModelType.PATIENT_RISK_DEMO,
        requested_by_user_id=actor.id,
        patient_id=resolved_pid,
        input_features=payload.model_dump(exclude={"patient_id"}),
        predicted_label=predicted_category,
        probability=round(confidence, 4),
        model_version=version,
        explanation={"class_probabilities": class_probs, "educational_demo_only": True},
    )
    db.add(log_entry)
    db.flush()

    log_audit_event(
        db,
        user_id=actor.id,
        action="ML_PATIENT_RISK_DEMO_PREDICTION",
        resource_type="prediction_log",
        resource_id=log_entry.id,
        details={"predicted_category": predicted_category, "confidence": round(confidence, 4)},
    )
    db.commit()

    return PatientRiskPredictResponse(
        prediction_id=log_entry.id,
        predicted_category=predicted_category,
        confidence=round(confidence, 4),
        class_probabilities=class_probs,
        important_features=important,
        model_version=version,
        disclaimer=(
            "EDUCATIONAL DEMONSTRATION ONLY: Clinically unvalidated synthetic labels. "
            "Do NOT use this output for medical diagnosis, treatment recommendations, "
            "or clinical decisions."
        ),
    )


def get_saved_metrics() -> MLMetricsResponse:
    no_show_path = EVAL_DIR / "no_show_metrics.json"
    risk_path = EVAL_DIR / "patient_risk_metrics.json"
    return MLMetricsResponse(
        no_show=json.loads(no_show_path.read_text(encoding="utf-8"))
        if no_show_path.exists()
        else None,
        patient_risk_demo=json.loads(risk_path.read_text(encoding="utf-8"))
        if risk_path.exists()
        else None,
    )


def list_prediction_logs(db: Session, actor: User, limit: int = 30) -> list[PredictionLog]:
    stmt = select(PredictionLog).order_by(PredictionLog.id.desc()).limit(limit)
    if actor.role == UserRole.PATIENT:
        stmt = stmt.where(PredictionLog.requested_by_user_id == actor.id)
    return list(db.scalars(stmt).all())
