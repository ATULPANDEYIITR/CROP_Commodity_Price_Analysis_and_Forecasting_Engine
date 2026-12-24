"""Transparent forecasting, rolling-origin backtesting, and empirical intervals."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

import numpy as np
import pandas as pd

from crop_engine.data import DataValidationError, normalize_price_data
from crop_engine.metrics import evaluate_forecast

MODEL_NAMES = (
    "Auto",
    "Seasonal naive",
    "Trend + seasonality",
    "Holt damped trend",
    "Moving average",
)
_MODEL_KEYS = {
    "Seasonal naive": "seasonal_naive",
    "Trend + seasonality": "trend_seasonal",
    "Holt damped trend": "holt_damped_trend",
    "Moving average": "moving_average",
}
_KEY_NAMES = {value: key for key, value in _MODEL_KEYS.items()}


@dataclass(frozen=True)
class ForecastResult:
    """Forecast outputs, validation observations, and rolling-origin diagnostics."""

    history: pd.DataFrame
    forecast: pd.DataFrame
    validation: pd.DataFrame
    selected_model: str
    metrics: dict[str, float]
    comparison: pd.DataFrame
    backtest: pd.DataFrame
    observations: int
    frequency: str
    interval_coverage: float
    interval_radius: float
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


def _fit_holt_damped(values: np.ndarray) -> tuple[float, float, float]:
    """Fit a small deterministic Holt grid using one-step-ahead training errors."""
    best_score = float("inf")
    best_state = (float(values[-1]), 0.0, 0.9)
    for alpha in (0.2, 0.5, 0.8):
        for beta in (0.1, 0.3):
            for phi in (0.8, 0.95):
                level = float(values[0])
                trend = float(values[1] - values[0])
                one_step: list[float] = []
                for observation in values[1:]:
                    prediction = level + phi * trend
                    one_step.append(prediction)
                    updated_level = alpha * float(observation) + (1 - alpha) * prediction
                    updated_trend = (
                        beta * (updated_level - level) + (1 - beta) * phi * trend
                    )
                    level, trend = updated_level, updated_trend
                score = float(np.mean(np.abs(np.asarray(one_step) - values[1:])))
                if score < best_score:
                    best_score = score
                    best_state = (level, trend, phi)
    return best_state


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
        harmonics = min(3, (period - 1) // 2, max(0, (values.size - 3) // 2))
        train_x = _feature_matrix(np.arange(values.size), period, harmonics)
        future_x = _feature_matrix(np.arange(values.size, values.size + horizon), period, harmonics)
        coefficients, *_ = np.linalg.lstsq(train_x, values.astype(float), rcond=None)
        prediction = future_x @ coefficients
    elif model == "holt_damped_trend":
        level, trend, damping = _fit_holt_damped(values.astype(float))
        prediction = np.asarray(
            [
                level + sum(damping**step * trend for step in range(1, offset + 1))
                for offset in range(1, horizon + 1)
            ],
            dtype=float,
        )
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


def _validate_single_series(data: pd.DataFrame) -> pd.DataFrame:
    clean = normalize_price_data(data)
    series_keys = clean[["commodity", "market", "unit"]].drop_duplicates()
    if len(series_keys) != 1:
        raise DataValidationError(
            "Forecast one commodity, market, and unit at a time. Filter the dataset first."
        )
    return clean


def rolling_origin_backtest(
    data: pd.DataFrame,
    horizon: int = 1,
    frequency: str = "MS",
    folds: int = 5,
) -> pd.DataFrame:
    """Evaluate every baseline over non-overlapping, expanding-window test folds.

    Each fold trains only on dates preceding its test block. Metrics are pooled
    over all out-of-sample predictions, while fold MAE dispersion is retained.
    """
    if not isinstance(horizon, int) or isinstance(horizon, bool) or not 1 <= horizon <= 36:
        raise ValueError("horizon must be an integer between 1 and 36.")
    if not isinstance(folds, int) or isinstance(folds, bool) or not 2 <= folds <= 10:
        raise ValueError("folds must be an integer between 2 and 10.")

    clean = _validate_single_series(data)
    series, _filled = _regularise_series(clean, frequency)
    values = series.to_numpy(dtype=float)
    period = _seasonal_period(frequency)
    minimum_training = max(6, min(period, max(6, values.size // 3)))
    available_folds = (values.size - minimum_training) // horizon
    actual_folds = min(folds, available_folds)
    if actual_folds < 2:
        raise DataValidationError(
            "Insufficient history for rolling-origin backtesting. "
            f"Need at least {minimum_training + 2 * horizon} aggregated observations "
            f"for {horizon}-period folds; found {values.size}."
        )

    first_origin = values.size - actual_folds * horizon
    rows: list[dict[str, float | int | str]] = []
    for display_name, model_key in _MODEL_KEYS.items():
        all_actual: list[float] = []
        all_predicted: list[float] = []
        fold_mae: list[float] = []
        for fold_index in range(actual_folds):
            origin = first_origin + fold_index * horizon
            train = values[:origin]
            actual = values[origin : origin + horizon]
            predicted = _predict(train, len(actual), model_key, period)
            all_actual.extend(actual.tolist())
            all_predicted.extend(predicted.tolist())
            fold_mae.append(evaluate_forecast(actual, predicted)["mae"])
        pooled = evaluate_forecast(all_actual, all_predicted)
        rows.append(
            {
                "model": display_name,
                "rolling_mae": pooled["mae"],
                "rolling_rmse": pooled["rmse"],
                "rolling_mape": pooled["mape"],
                "rolling_smape": pooled["smape"],
                "rolling_wape": pooled["wape"],
                "folds": actual_folds,
                "horizon": horizon,
                "fold_mae_std": float(np.std(fold_mae, ddof=1)) if len(fold_mae) > 1 else 0.0,
            }
        )
    return pd.DataFrame(rows).sort_values("rolling_mae", kind="stable").reset_index(drop=True)


def forecast_prices(
    data: pd.DataFrame,
    horizon: int = 6,
    frequency: str = "MS",
    model: str = "Auto",
    interval_coverage: float = 0.8,
) -> ForecastResult:
    """Forecast one series using rolling-origin model selection and holdout intervals."""
    if not isinstance(horizon, int) or isinstance(horizon, bool) or not 1 <= horizon <= 36:
        raise ValueError("horizon must be an integer between 1 and 36.")
    if model not in MODEL_NAMES:
        raise ValueError(f"model must be one of: {', '.join(MODEL_NAMES)}.")
    if not isinstance(interval_coverage, (int, float)) or not 0.5 <= interval_coverage <= 0.99:
        raise ValueError("interval_coverage must be between 0.50 and 0.99.")

    clean = _validate_single_series(data)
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
    holdout_results: list[tuple[str, dict[str, float], np.ndarray]] = []
    for candidate in _MODEL_KEYS.values():
        predicted = _predict(train, len(actual), candidate, period)
        holdout_results.append((candidate, evaluate_forecast(actual, predicted), predicted))

    backtest_horizon = min(horizon, max(1, values.size // 12))
    backtest: pd.DataFrame
    backtest_warnings: list[str] = []
    try:
        backtest = rolling_origin_backtest(
            clean, horizon=backtest_horizon, frequency=frequency, folds=5
        )
    except DataValidationError:
        backtest = pd.DataFrame()
        backtest_warnings.append(
            "Not enough history for multiple rolling-origin folds; model selection uses "
            "the final chronological holdout instead."
        )

    if model == "Auto" and not backtest.empty:
        selected_name = str(backtest.iloc[0]["model"])
        selected_key = _MODEL_KEYS[selected_name]
    elif model == "Auto":
        selected_key = min(holdout_results, key=lambda item: item[1]["mae"])[0]
        selected_name = _KEY_NAMES[selected_key]
    else:
        selected_key = _MODEL_KEYS[model]
        selected_name = model

    selected_metrics, selected_predictions = next(
        (metrics, predictions)
        for key, metrics, predictions in holdout_results
        if key == selected_key
    )
    comparison = pd.DataFrame(
        [{"model": _KEY_NAMES[key], **metrics} for key, metrics, _prediction in holdout_results]
    )
    if not backtest.empty:
        comparison = comparison.merge(backtest, on="model", how="left")
        comparison = comparison.sort_values("rolling_mae", kind="stable")
    else:
        comparison = comparison.sort_values("mae", kind="stable")
    comparison = comparison.reset_index(drop=True)

    absolute_residuals = np.abs(actual - selected_predictions)
    conformal_rank = min(
        len(absolute_residuals),
        max(1, ceil((len(absolute_residuals) + 1) * float(interval_coverage))),
    )
    interval_radius = float(np.sort(absolute_residuals)[conformal_rank - 1])
    final_prediction = _predict(values, horizon, selected_key, period)
    offset = pd.tseries.frequencies.to_offset(frequency)
    future_dates = pd.date_range(
        start=series.index[-1] + offset,
        periods=horizon,
        freq=frequency,
    )
    forecast_frame = pd.DataFrame(
        {
            "date": future_dates,
            "forecast": final_prediction,
            "lower_bound": np.maximum(final_prediction - interval_radius, 0.0),
            "upper_bound": final_prediction + interval_radius,
            "interval_radius": interval_radius,
            "interval_coverage": float(interval_coverage),
        }
    )
    history_frame = pd.DataFrame({"date": series.index, "price": values})
    validation_frame = pd.DataFrame(
        {"date": validation_dates, "actual": actual, "predicted": selected_predictions}
    )
    warnings = list(backtest_warnings)
    if values.size < max(12, period):
        warnings.append(
            "History is shorter than one full seasonal cycle; seasonal behaviour may be unstable."
        )
    if filled_periods:
        warnings.append(
            f"{filled_periods} empty period(s) were forward-filled from the last known price."
        )
    if len(actual) < 10:
        warnings.append(
            "The empirical residual interval is based on a small holdout sample; "
            "interpret its width cautiously."
        )
    return ForecastResult(
        history=history_frame,
        forecast=forecast_frame,
        validation=validation_frame,
        selected_model=selected_name,
        metrics=selected_metrics,
        comparison=comparison,
        backtest=backtest,
        observations=int(values.size),
        frequency=frequency,
        interval_coverage=float(interval_coverage),
        interval_radius=interval_radius,
        warnings=tuple(warnings),
    )
