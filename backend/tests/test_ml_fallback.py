"""Verify ML endpoints degrade safely when trained Joblib artifacts are not yet present."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import BACKEND_DIR, get_settings


def test_ml_endpoints_handle_missing_models_gracefully(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    settings = get_settings()
    no_show_path = BACKEND_DIR / Path(settings.no_show_model_path)
    if no_show_path.exists():
        # Artifacts exist in this environment; full inference tests run in test_ml.py
        return

    resp = client.post(
        "/api/ml/no-show/predict",
        headers=admin_headers,
        json={
            "patient_age": 30,
            "previous_appointment_count": 3,
            "previous_no_show_count": 1,
            "days_between_booking_and_appointment": 10,
            "appointment_weekday": 1,
            "appointment_hour": 10,
            "reminder_sent": True,
        },
    )
    assert resp.status_code == 503
    assert "training script" in resp.json()["detail"].lower()

    metrics_resp = client.get("/api/ml/metrics", headers=admin_headers)
    assert metrics_resp.status_code == 200
    assert "no_show" in metrics_resp.json()
    assert "patient_risk_demo" in metrics_resp.json()
