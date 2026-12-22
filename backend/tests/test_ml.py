"""Tests for both ML prediction workflows, validation, disclaimers, and metrics."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import BACKEND_DIR, get_settings

_settings = get_settings()
_MODELS_PRESENT = (BACKEND_DIR / _settings.no_show_model_path).exists() and (
    BACKEND_DIR / _settings.patient_risk_model_path
).exists()

pytestmark = pytest.mark.skipif(
    not _MODELS_PRESENT,
    reason="Trained .joblib artifacts missing (run ml.training scripts in an environment where scikit-learn loads).",
)


def test_no_show_prediction_and_logging(
    client: TestClient,
    patient_headers: dict[str, str],
) -> None:
    resp = client.post(
        "/api/ml/no-show/predict",
        headers=patient_headers,
        json={
            "patient_age": 32,
            "previous_appointment_count": 5,
            "previous_no_show_count": 2,
            "days_between_booking_and_appointment": 21,
            "appointment_weekday": 0,
            "appointment_hour": 16,
            "reminder_sent": False,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert 0.0 <= data["no_show_probability"] <= 1.0
    assert data["predicted_label"] in ("no_show", "attended")
    assert "estimate" in data["explanation"].lower()
    assert len(data["top_features"]) >= 3

    # Invalid ratio (more no-shows than total appointments) rejected
    bad = client.post(
        "/api/ml/no-show/predict",
        headers=patient_headers,
        json={
            "patient_age": 32,
            "previous_appointment_count": 2,
            "previous_no_show_count": 5,
            "days_between_booking_and_appointment": 7,
            "appointment_weekday": 2,
            "appointment_hour": 10,
            "reminder_sent": True,
        },
    )
    assert bad.status_code == 422

    # Prediction logged in history
    history = client.get("/api/ml/predictions", headers=patient_headers)
    assert history.status_code == 200
    assert len(history.json()) >= 1


def test_patient_risk_demo_prediction_and_metrics(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    resp = client.post(
        "/api/ml/patient-risk/predict",
        headers=admin_headers,
        json={
            "age": 48,
            "missed_appointments_last_year": 3,
            "pending_invoices_count": 2,
            "avg_days_since_last_visit": 140,
            "annual_visits": 4,
            "reminder_response_rate": 0.35,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["predicted_category"] in ("demo_low", "demo_moderate", "demo_elevated")
    assert 0.0 <= data["confidence"] <= 1.0
    assert "unvalidated" in data["disclaimer"].lower()
    assert len(data["important_features"]) == 6

    metrics = client.get("/api/ml/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["no_show"] is not None
    assert m["patient_risk_demo"] is not None
    assert len(m["no_show"]["confusion_matrix"]) == 2
    assert len(m["patient_risk_demo"]["confusion_matrix"]) == 3
