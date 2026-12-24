"""Descriptive crop-price analytics, robust anomaly flags, and market scorecards."""

from __future__ import annotations

import numpy as np
import pandas as pd

from crop_engine.data import DataValidationError, normalize_price_data

_ALLOWED_FREQUENCIES = {"D", "W-SUN", "MS", "QS"}


def _selected_series(
    data: pd.DataFrame,
    commodity: str,
    market: str,
    unit: str,
    frequency: str,
) -> pd.Series:
    if frequency not in _ALLOWED_FREQUENCIES:
        raise ValueError("frequency must be one of D, W-SUN, MS, or QS.")
    clean = normalize_price_data(data)
    selected = clean.loc[
        clean["commodity"].eq(commodity)
        & clean["market"].eq(market)
        & clean["unit"].eq(unit)
    ]
    if selected.empty:
        raise DataValidationError(
            f"No observations found for {commodity} in {market} with unit {unit}."
        )
    grouped = selected.set_index("date")["price"].sort_index().resample(frequency).mean()
    full_index = pd.date_range(grouped.index.min(), grouped.index.max(), freq=frequency)
    return grouped.reindex(full_index).ffill().dropna().rename("price")


def build_price_analytics(
    data: pd.DataFrame,
    commodity: str,
    market: str,
    unit: str,
    frequency: str = "MS",
    window: int = 3,
) -> tuple[pd.DataFrame, dict[str, float | int | str]]:
    """Build price momentum, moving average, volatility, and drawdown diagnostics."""
    if not isinstance(window, int) or isinstance(window, bool) or not 2 <= window <= 24:
        raise ValueError("window must be an integer between 2 and 24.")
    series = _selected_series(data, commodity, market, unit, frequency)
    if len(series) < 2:
        raise DataValidationError("At least two aggregated observations are required.")
    returns = series.pct_change() * 100
    moving_average = series.rolling(window=window, min_periods=1).mean()
    rolling_volatility = returns.rolling(window=window, min_periods=2).std()
    drawdown = (series / series.cummax() - 1) * 100
    frame = pd.DataFrame(
        {
            "date": series.index,
            "price": series.to_numpy(dtype=float),
            "change_pct": returns.to_numpy(dtype=float),
            "moving_average": moving_average.to_numpy(dtype=float),
            "rolling_volatility_pct": rolling_volatility.to_numpy(dtype=float),
            "drawdown_pct": drawdown.to_numpy(dtype=float),
        }
    )
    latest_change = float(returns.iloc[-1]) if pd.notna(returns.iloc[-1]) else 0.0
    first = float(series.iloc[0])
    last = float(series.iloc[-1])
    mean = float(series.mean())
    price_std = float(series.std(ddof=1)) if len(series) > 1 else 0.0
    return_std = float(returns.dropna().std(ddof=1)) if returns.notna().sum() > 1 else 0.0
    summary: dict[str, float | int | str] = {
        "observations": int(len(series)),
        "start_date": series.index.min().strftime("%Y-%m-%d"),
        "end_date": series.index.max().strftime("%Y-%m-%d"),
        "latest_price": last,
        "latest_change_pct": latest_change,
        "period_change_pct": ((last / first) - 1) * 100 if first else 0.0,
        "mean_price": mean,
        "median_price": float(series.median()),
        "coefficient_of_variation_pct": (price_std / mean) * 100 if mean else 0.0,
        "return_volatility_pct": return_std,
        "max_drawdown_pct": float(drawdown.min()),
        "latest_moving_average": float(moving_average.iloc[-1]),
    }
    return frame, summary


def detect_price_anomalies(
    analytics: pd.DataFrame,
    threshold: float = 3.5,
) -> pd.DataFrame:
    """Flag unusually large period returns using the modified robust z-score."""
    if not isinstance(threshold, (int, float)) or not 2.0 <= threshold <= 8.0:
        raise ValueError("threshold must be between 2.0 and 8.0.")
    required = {"date", "price", "change_pct"}
    missing = required.difference(analytics.columns)
    if missing:
        raise ValueError(f"analytics is missing columns: {', '.join(sorted(missing))}.")
    frame = analytics.copy()
    changes = pd.to_numeric(frame["change_pct"], errors="coerce")
    valid = changes.dropna()
    if valid.empty:
        frame["robust_z_score"] = np.nan
        frame["is_anomaly"] = False
        return frame
    centre = float(valid.median())
    deviation = np.abs(valid - centre)
    mad = float(deviation.median())
    if mad > np.finfo(float).eps:
        robust_scores = 0.6745 * (changes - centre) / mad
    else:
        nonzero_deviation = np.abs(changes - centre) > np.finfo(float).eps
        robust_scores = pd.Series(0.0, index=frame.index)
        robust_scores.loc[nonzero_deviation] = (
            np.sign(changes.loc[nonzero_deviation] - centre) * (threshold + 1.0)
        )
    frame["robust_z_score"] = robust_scores
    frame["is_anomaly"] = frame["robust_z_score"].abs() >= threshold
    return frame


def build_market_scorecard(
    data: pd.DataFrame,
    commodity: str,
    unit: str,
    frequency: str = "MS",
) -> pd.DataFrame:
    """Compare markets for one commodity and one common price unit."""
    if frequency not in _ALLOWED_FREQUENCIES:
        raise ValueError("frequency must be one of D, W-SUN, MS, or QS.")
    clean = normalize_price_data(data)
    selected = clean.loc[
        clean["commodity"].eq(commodity) & clean["unit"].eq(unit)
    ]
    if selected.empty:
        raise DataValidationError(
            f"No observations found for {commodity} with price unit {unit}."
        )
    rows: list[dict[str, float | int | str]] = []
    for market, market_data in selected.groupby("market", sort=True):
        grouped = market_data.set_index("date")["price"].sort_index().resample(frequency).mean()
        grouped = grouped.dropna()
        if grouped.empty:
            continue
        changes = grouped.pct_change().dropna() * 100
        rows.append(
            {
                "market": str(market),
                "price_as_of": grouped.index[-1].strftime("%Y-%m-%d"),
                "latest_price": float(grouped.iloc[-1]),
                "period_change_pct": float(changes.iloc[-1]) if not changes.empty else 0.0,
                "mean_price": float(grouped.mean()),
                "median_price": float(grouped.median()),
                "return_volatility_pct": (
                    float(changes.std(ddof=1)) if len(changes) > 1 else 0.0
                ),
                "observations": int(len(grouped)),
                "minimum_price": float(grouped.min()),
                "maximum_price": float(grouped.max()),
            }
        )
    if not rows:
        raise DataValidationError("No market observations are available for comparison.")
    return (
        pd.DataFrame(rows)
        .sort_values("latest_price", ascending=False, kind="stable")
        .reset_index(drop=True)
    )
