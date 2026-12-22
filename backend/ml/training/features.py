"""Pure pandas/numpy feature engineering shared between training and inference."""

import numpy as np
import pandas as pd

BASE_FEATURES = [
    "patient_age",
    "previous_appointment_count",
    "previous_no_show_count",
    "days_between_booking_and_appointment",
    "appointment_weekday",
    "appointment_hour",
    "reminder_sent",
]

MODEL_FEATURES = BASE_FEATURES + [
    "previous_no_show_rate",
    "is_long_lead_time",
]


def engineer_no_show_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create derived features shared consistently between training and inference."""
    out = df[BASE_FEATURES].copy()
    prev_appts = out["previous_appointment_count"].fillna(0).clip(lower=0)
    prev_no_shows = out["previous_no_show_count"].fillna(0).clip(lower=0)
    out["previous_no_show_rate"] = np.where(
        prev_appts > 0,
        (prev_no_shows / np.maximum(prev_appts, 1)).clip(0, 1),
        0.0,
    )
    out["is_long_lead_time"] = (
        out["days_between_booking_and_appointment"].fillna(0) >= 14
    ).astype(float)
    return out[MODEL_FEATURES]
