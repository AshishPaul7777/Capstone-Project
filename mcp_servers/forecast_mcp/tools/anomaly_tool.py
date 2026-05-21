"""Anomaly detection: IsolationForest + rolling Z-score."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def detect_anomaly(values: list[float], threshold: float = 2.5) -> dict:
    if not values:
        return {"anomalies": [], "iso_anomalies": []}

    s = pd.Series(values).interpolate().ffill().bfill().astype(float)

    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    s = s.clip(lower, upper)

    rolling_mean = s.rolling(window=10, min_periods=1).mean()
    rolling_std = s.rolling(window=10, min_periods=1).std().fillna(1.0).replace(0, 1.0)
    z = (s - rolling_mean) / rolling_std
    z_anomalies = [
        {"index": int(i), "value": float(s.iloc[i]), "z": float(z.iloc[i])}
        for i in range(len(s)) if abs(z.iloc[i]) >= threshold
    ]

    iso = IsolationForest(contamination=0.05, random_state=42)
    labels = iso.fit_predict(s.values.reshape(-1, 1))
    iso_anomalies = [
        {"index": int(i), "value": float(s.iloc[i])}
        for i in range(len(s)) if labels[i] == -1
    ]

    max_z = float(np.max(np.abs(z.values))) if len(z) else 0.0
    return {
        "anomalies": z_anomalies,
        "iso_anomalies": iso_anomalies,
        "max_z": max_z,
    }
