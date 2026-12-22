"""Machine Learning REST endpoints for predictions, metrics, and history."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.ml import (
    MLMetricsResponse,
    NoShowPredictRequest,
    NoShowPredictResponse,
    PatientRiskPredictRequest,
    PatientRiskPredictResponse,
    PredictionLogItem,
)
from app.services.ml_service import (
    get_saved_metrics,
    list_prediction_logs,
    predict_no_show,
    predict_patient_risk_demo,
)

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.post(
    "/no-show/predict",
    response_model=NoShowPredictResponse,
    summary="Predict appointment no-show probability (estimate, not certainty)",
)
def no_show_prediction(
    payload: NoShowPredictRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NoShowPredictResponse:
    return predict_no_show(db, payload, actor=current_user)


@router.post(
    "/patient-risk/predict",
    response_model=PatientRiskPredictResponse,
    summary="Educational synthetic patient risk demo classification (non-clinical)",
)
def patient_risk_prediction(
    payload: PatientRiskPredictRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientRiskPredictResponse:
    return predict_patient_risk_demo(db, payload, actor=current_user)


@router.get(
    "/metrics",
    response_model=MLMetricsResponse,
    summary="Get evaluation metrics and confusion matrices for both trained ML models",
)
def model_metrics(_: User = Depends(get_current_user)) -> MLMetricsResponse:
    return get_saved_metrics()


@router.get(
    "/predictions",
    response_model=list[PredictionLogItem],
    summary="View recent prediction logs (role-scoped)",
)
def prediction_history(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PredictionLogItem]:
    return list_prediction_logs(db, actor=current_user, limit=limit)
