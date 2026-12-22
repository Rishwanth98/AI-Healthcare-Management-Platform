"""Train and evaluate Model 2: Educational Patient Risk Classification Demo.

IMPORTANT: Uses synthetic, clinically unvalidated data and labels ONLY.
Never use outputs for medical diagnosis, treatment, or clinical decisions.

Run from backend/:
    python -m ml.training.train_patient_risk
"""

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from ml.training.generate_datasets import generate_patient_risk_demo_dataset

ML_DIR = Path(__file__).resolve().parents[1]
DATASET_PATH = ML_DIR / "datasets" / "patient_risk_demo.csv"
MODEL_PATH = ML_DIR / "models" / "patient_risk_rf.joblib"
METRICS_PATH = ML_DIR / "evaluation" / "patient_risk_metrics.json"

RISK_FEATURES = [
    "age",
    "missed_appointments_last_year",
    "pending_invoices_count",
    "avg_days_since_last_visit",
    "annual_visits",
    "reminder_response_rate",
]

CLASSES = ["demo_low", "demo_moderate", "demo_elevated"]


def train() -> dict:
    if not DATASET_PATH.exists():
        generate_patient_risk_demo_dataset()

    df = pd.read_csv(DATASET_PATH)
    X = df[RISK_FEATURES].copy()
    y = df["demo_risk_tier"].astype(str)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=77, stratify=y
    )

    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=9,
                    min_samples_leaf=4,
                    class_weight="balanced",
                    random_state=77,
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES)
    rf: RandomForestClassifier = pipeline.named_steps["classifier"]

    importances = sorted(
        [
            {"feature": name, "importance": round(float(score), 4)}
            for name, score in zip(RISK_FEATURES, rf.feature_importances_)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )

    metrics = {
        "model_name": "Patient Risk Classification Demonstration (Non-Clinical)",
        "model_version": "1.0.0",
        "dataset": "synthetic_patient_risk_demo.csv",
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision_macro": round(
            float(precision_score(y_test, y_pred, average="macro", zero_division=0)), 4
        ),
        "recall_macro": round(
            float(recall_score(y_test, y_pred, average="macro", zero_division=0)), 4
        ),
        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        "confusion_matrix": cm.tolist(),
        "labels": CLASSES,
        "classification_report": classification_report(
            y_test, y_pred, labels=CLASSES, output_dict=True
        ),
        "feature_importances": importances,
        "features": RISK_FEATURES,
        "disclaimer": (
            "EDUCATIONAL DEMONSTRATION ONLY: Clinically unvalidated synthetic labels. "
            "Do NOT use this output for medical diagnosis, treatment recommendations, "
            "or clinical decisions."
        ),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(
        {"pipeline": pipeline, "features": RISK_FEATURES, "labels": CLASSES, "version": "1.0.0"},
        MODEL_PATH,
    )
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    result = train()
    print("Patient Risk Demo Model Trained Successfully")
    print(
        f"Accuracy={result['accuracy']} Macro-P={result['precision_macro']} "
        f"Macro-R={result['recall_macro']} Macro-F1={result['f1_macro']}"
    )
    print("Confusion Matrix:", result["confusion_matrix"])
