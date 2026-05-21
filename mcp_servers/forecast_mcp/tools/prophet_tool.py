"""Prophet forecast."""
from __future__ import annotations

import pandas as pd
from prophet import Prophet


def run_prophet(series: list[dict], periods: int = 14) -> dict:
    """series: [{ds: 'YYYY-MM-DD', y: float}, ...]"""
    if not series:
        return {"error": "empty series"}
    df = pd.DataFrame(series)
    df["ds"] = pd.to_datetime(df["ds"])
    model = Prophet(changepoint_prior_scale=0.05, interval_width=0.95)
    model.fit(df)
    future = model.make_future_dataframe(periods=periods)
    forecast = model.predict(future)
    tail = forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(periods)
    return {
        "forecast": [
            {
                "ds": r["ds"].strftime("%Y-%m-%d"),
                "yhat": float(r["yhat"]),
                "yhat_lower": float(r["yhat_lower"]),
                "yhat_upper": float(r["yhat_upper"]),
            }
            for _, r in tail.iterrows()
        ]
    }
