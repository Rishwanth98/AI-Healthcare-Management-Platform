"""Train and evaluate Model 1: Appointment No-Show Prediction (Random Forest).

Run from backend/:
    python -m ml.training.train_no_show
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
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from ml.training.features import MODEL_FEATURES, engineer_no_show_features
from ml.training.generate_datasets import generate_no_show_dataset

ML_DIR = Path(__file__).resolve().parents[1]
DATASET_PATH = ML_DIR / "datasets" / "appointments_no_show.csv"
MODEL_PATH = ML_DIR / "models" / "no_show_rf.joblib"
METRICS_PATH = ML_DIR / "evaluation" / "no_show_metrics.json"


def train() -> dict:
    if not DATASET_PATH.exists():
        generate_no_show_dataset()

    raw_df = pd.read_csv(DATASET_PATH)
    X = engineer_no_show_features(raw_df)
    y = raw_df["no_show"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=10,
                    min_samples_leaf=4,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred)

    rf: RandomForestClassifier = pipeline.named_steps["classifier"]
    importances = sorted(
        [
            {"feature": name, "importance": round(float(score), 4)}
            for name, score in zip(MODEL_FEATURES, rf.feature_importances_)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )

    metrics = {
        "model_name": "Appointment No-Show Prediction (Random Forest)",
        "model_version": "1.0.0",
        "dataset": "synthetic_appointments_no_show.csv",
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "positive_rate_test": round(float(y_test.mean()), 4),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "confusion_matrix": cm.tolist(),
        "labels": ["attended", "no_show"],
        "classification_report": classification_report(
            y_test, y_pred, target_names=["attended", "no_show"], output_dict=True
        ),
        "feature_importances": importances,
        "features": MODEL_FEATURES,
        "disclaimer": (
            "Synthetic demonstration model. Predicted probabilities are statistical "
            "estimates, not certainties."
        ),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump({"pipeline": pipeline, "features": MODEL_FEATURES, "version": "1.0.0"}, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    result = train()
    print("No-Show Model Trained Successfully")
    print(
        f"Accuracy={result['accuracy']} Precision={result['precision']} "
        f"Recall={result['recall']} F1={result['f1_score']} ROC-AUC={result['roc_auc']}"
    )
    print("Confusion Matrix:", result["confusion_matrix"])
