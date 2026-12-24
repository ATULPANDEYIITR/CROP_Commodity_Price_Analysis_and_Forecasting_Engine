"""Transparent baseline forecasting and chronological holdout evaluation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from crop_engine.data import DataValidationError, normalize_price_data
from crop_engine.metrics import evaluate_forecast

MODEL_NAMES = ("Auto", "Seasonal naive", "Trend + seasonality", "Moving average")
_MODEL_KEYS = {
    "Seasonal naive": "seasonal_naive",
    "Trend + seasonality": "trend_seasonal",
    "Moving average": "moving_average",
}


@dataclass(frozen=True)
class ForecastResult:
    """Forecast outputs and the chronological holdout results used for selection."""

    history: pd.DataFrame
    forecast: pd.DataFrame
    validation: pd.DataFrame
    selected_model: str
    metrics: dict[str, float]
    comparison: pd.DataFrame
    observations: int
    frequency: str
    warnings: tuple[str, ...] = ()


def _seasonal_period(frequency: str) -> int:
    if frequency == "MS":
        return 12
    if frequency.startswith("W"):
        return 52
    if frequency == "D":
        return 7
    if frequency == "QS":
        return 4
    raise ValueError("Frequency must be one of D, W-SUN, MS, or QS.")


def _feature_matrix(lengths: np.ndarray, period: int, harmonics: int) -> np.ndarray:
    trend = lengths.astype(float)
    columns = [np.ones_like(trend), trend]
    for harmonic in range(1, harmonics + 1):
        angle = 2 * np.pi * harmonic * trend / period
        columns.extend((np.sin(angle), np.cos(angle)))
    return np.column_stack(columns)


def _predict(values: np.ndarray, horizon: int, model: str, period: int) -> np.ndarray:
    if values.size < 2:
        raise ValueError("At least two observations are required to fit a forecast.")
    if model == "seasonal_naive":
        cycle = values[-min(period, values.size) :]
        prediction = np.resize(cycle, horizon).astype(float)
    elif model == "moving_average":
        window = min(max(3, period // 4), values.size)
        prediction = np.full(horizon, float(np.mean(values[-window:])))
    elif model == "trend_seasonal":
        # Limit seasonal degrees of freedom when the training window is short.
        harmonics = min(3, (period - 1) // 2, max(0, (values.size - 3) // 2))
        train_x = _feature_matrix(np.arange(values.size), period, harmonics)
        future_x = _feature_matrix(
            np.arange(values.size, values.size + horizon), period, harmonics
        )
        coefficients, *_ = np.linalg.lstsq(train_x, values.astype(float), rcond=None)
        prediction = future_x @ coefficients
    else:
        raise ValueError(f"Unsupported forecasting model: {model}")
    return np.maximum(prediction, 0.0)


def _regularise_series(data: pd.DataFrame, frequency: str) -> tuple[pd.Series, int]:
    if frequency not in {"D", "W-SUN", "MS", "QS"}:
        raise ValueError("Frequency must be one of D, W-SUN, MS, or QS.")
    grouped = data.set_index("date")["price"].sort_index().resample(frequency).mean()
    if grouped.empty:
        raise DataValidationError("No observations are available for the selected series.")
    full_index = pd.date_range(grouped.index.min(), grouped.index.max(), freq=frequency)
    regular = grouped.reindex(full_index)
    filled_periods = int(regular.isna().sum())
    # Forward-fill only: interpolation would use future observations and leak
    # information from the validation window into the training history.
    regular = regular.ffill().dropna()
    regular.name = "price"
    return regular, filled_periods


def forecast_prices(
    data: pd.DataFrame,
    horizon: int = 6,
    frequency: str = "MS",
    model: str = "Auto",
) -> ForecastResult:
    """Forecast one commodity-market-unit series using a chronological holdout.

    ``data`` must contain a single comparable series. ``Auto`` selects the model
    with the lowest MAE on the final chronological holdout; it does not shuffle
    observations or use future values to fit the model.
    """
    if not isinstance(horizon, int) or isinstance(horizon, bool) or not 1 <= horizon <= 36:
        raise ValueError("horizon must be an integer between 1 and 36.")
    if model not in MODEL_NAMES:
        raise ValueError(f"model must be one of: {', '.join(MODEL_NAMES)}.")

    clean = normalize_price_data(data)
    series_keys = clean[["commodity", "market", "unit"]].drop_duplicates()
    if len(series_keys) != 1:
        raise DataValidationError(
            "Forecast one commodity, market, and unit at a time. Filter the dataset first."
        )
    series, filled_periods = _regularise_series(clean, frequency)
    values = series.to_numpy(dtype=float)
    if values.size < 6:
        raise DataValidationError(
            f"At least 6 {frequency} observations are required; found {values.size}."
        )

    period = _seasonal_period(frequency)
    holdout_size = min(12, max(2, int(round(values.size * 0.2))), values.size - 4)
    split = values.size - holdout_size
    train, actual = values[:split], values[split:]
    validation_dates = series.index[split:]
    candidate_results: list[tuple[str, dict[str, float], np.ndarray]] = []
    for candidate in _MODEL_KEYS.values():
        predicted = _predict(train, len(actual), candidate, period)
        candidate_results.append((candidate, evaluate_forecast(actual, predicted), predicted))
    if model == "Auto":
        selected_key, selected_metrics, selected_predictions = min(
            candidate_results, key=lambda item: item[1]["mae"]
        )
    else:
        selected_key = _MODEL_KEYS[model]
        selected_key, selected_metrics, selected_predictions = next(
            item for item in candidate_results if item[0] == selected_key
        )
    comparison = pd.DataFrame(
        [
            {"model": key, **metrics}
            for key, metrics, _prediction in candidate_results
        ]
    ).sort_values("mae", kind="stable").reset_index(drop=True)
    selected_name = next(name for name, key in _MODEL_KEYS.items() if key == selected_key)

    final_prediction = _predict(values, horizon, selected_key, period)
    offset = pd.tseries.frequencies.to_offset(frequency)
    future_dates = pd.date_range(
        start=series.index[-1] + offset,
        periods=horizon,
        freq=frequency,
    )
    uncertainty = max(selected_metrics["rmse"] * 1.28, 0.0)
    forecast_frame = pd.DataFrame(
        {
            "date": future_dates,
            "forecast": final_prediction,
            "lower_bound": np.maximum(final_prediction - uncertainty, 0.0),
            "upper_bound": final_prediction + uncertainty,
        }
    )
    history_frame = pd.DataFrame({"date": series.index, "price": values})
    validation_frame = pd.DataFrame(
        {"date": validation_dates, "actual": actual, "predicted": selected_predictions}
    )
    warnings: list[str] = []
    if values.size < max(12, period):
        warnings.append(
            "History is shorter than one full seasonal cycle; seasonal behaviour may be unstable."
        )
    if filled_periods:
        warnings.append(
            f"{filled_periods} empty period(s) were forward-filled from the last known price."
        )
    return ForecastResult(
        history=history_frame,
        forecast=forecast_frame,
        validation=validation_frame,
        selected_model=selected_name,
        metrics=selected_metrics,
        comparison=comparison,
        observations=int(values.size),
        frequency=frequency,
        warnings=tuple(warnings),
    )
