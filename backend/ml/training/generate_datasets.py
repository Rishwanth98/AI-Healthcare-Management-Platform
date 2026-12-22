"""Synthetic dataset generator for both educational ML workflows.

All data produced here is 100% synthetic and clinically unvalidated.
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATASETS_DIR = Path(__file__).resolve().parents[1] / "datasets"


def generate_no_show_dataset(n_samples: int = 2500, seed: int = 42) -> Path:
    """Generate synthetic appointment attendance / no-show records."""
    rng = np.random.default_rng(seed)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)

    patient_age = rng.integers(18, 82, size=n_samples).astype(float)
    prev_appts = rng.integers(0, 15, size=n_samples)
    prev_no_shows = np.array(
        [rng.integers(0, count + 1) if count > 0 else 0 for count in prev_appts],
        dtype=float,
    )
    lead_days = rng.exponential(scale=10.0, size=n_samples).clip(0, 60).round(0)
    weekday = rng.integers(0, 6, size=n_samples)
    hour = rng.integers(8, 18, size=n_samples)
    reminder_sent = rng.binomial(1, 0.72, size=n_samples)

    prev_rate = np.where(prev_appts > 0, prev_no_shows / np.maximum(prev_appts, 1), 0.12)
    # Synthetic latent log-odds driving realistic patterns
    logit = (
        -1.75
        + 2.4 * prev_rate
        + 0.045 * lead_days
        - 1.05 * reminder_sent
        + 0.35 * (weekday == 0)
        + 0.25 * (hour >= 16)
        - 0.012 * (patient_age - 35)
        + rng.normal(0, 0.45, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    no_show = (rng.random(n_samples) < prob).astype(int)

    df = pd.DataFrame(
        {
            "patient_age": patient_age,
            "previous_appointment_count": prev_appts.astype(float),
            "previous_no_show_count": prev_no_shows,
            "days_between_booking_and_appointment": lead_days,
            "appointment_weekday": weekday,
            "appointment_hour": hour,
            "reminder_sent": reminder_sent,
            "no_show": no_show,
        }
    )

    # Inject small missing values (~3%) to exercise pipeline imputation
    for col in ("patient_age", "days_between_booking_and_appointment", "previous_no_show_count"):
        mask = rng.random(n_samples) < 0.03
        df.loc[mask, col] = np.nan

    out_path = DATASETS_DIR / "appointments_no_show.csv"
    df.to_csv(out_path, index=False)
    return out_path


def generate_patient_risk_demo_dataset(n_samples: int = 2000, seed: int = 77) -> Path:
    """Generate synthetic, CLINICALLY UNVALIDATED educational classification data.

    Labels represent administrative engagement demonstration tiers only — never
    medical diagnoses, prognosis, or clinical triage decisions.
    """
    rng = np.random.default_rng(seed)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)

    age = rng.integers(18, 85, size=n_samples).astype(float)
    missed_last_year = rng.poisson(1.4, size=n_samples).clip(0, 10).astype(float)
    pending_invoices = rng.poisson(0.9, size=n_samples).clip(0, 6).astype(float)
    avg_days_since_visit = rng.integers(7, 365, size=n_samples).astype(float)
    annual_visits = rng.integers(1, 16, size=n_samples).astype(float)
    reminder_response_rate = rng.uniform(0.1, 1.0, size=n_samples).round(2)

    score = (
        0.35 * missed_last_year
        + 0.45 * pending_invoices
        + 0.004 * avg_days_since_visit
        + 0.015 * np.maximum(age - 45, 0)
        - 1.6 * reminder_response_rate
        + rng.normal(0, 0.35, size=n_samples)
    )

    labels = np.where(
        score < 0.25,
        "demo_low",
        np.where(score < 1.35, "demo_moderate", "demo_elevated"),
    )

    df = pd.DataFrame(
        {
            "age": age,
            "missed_appointments_last_year": missed_last_year,
            "pending_invoices_count": pending_invoices,
            "avg_days_since_last_visit": avg_days_since_visit,
            "annual_visits": annual_visits,
            "reminder_response_rate": reminder_response_rate,
            "demo_risk_tier": labels,
        }
    )

    for col in ("avg_days_since_last_visit", "reminder_response_rate"):
        mask = rng.random(n_samples) < 0.03
        df.loc[mask, col] = np.nan

    out_path = DATASETS_DIR / "patient_risk_demo.csv"
    df.to_csv(out_path, index=False)
    return out_path


if __name__ == "__main__":
    p1 = generate_no_show_dataset()
    p2 = generate_patient_risk_demo_dataset()
    print("Generated synthetic datasets:")
    print(" -", p1)
    print(" -", p2)
