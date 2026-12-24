"""Forecast evaluation metrics with explicit handling of zero denominators."""

from __future__ import annotations

import numpy as np


def evaluate_forecast(actual: object, predicted: object) -> dict[str, float]:
    """Calculate MAE, RMSE, MAPE, sMAPE, and WAPE (percentage metrics in %)."""
    truth = np.asarray(actual, dtype=float).reshape(-1)
    estimate = np.asarray(predicted, dtype=float).reshape(-1)
    if truth.size == 0 or truth.size != estimate.size:
        raise ValueError("Actual and predicted values must have the same non-zero length.")
    if not np.isfinite(truth).all() or not np.isfinite(estimate).all():
        raise ValueError("Actual and predicted values must all be finite.")

    errors = estimate - truth
    absolute_errors = np.abs(errors)
    mae = float(np.mean(absolute_errors))
    rmse = float(np.sqrt(np.mean(np.square(errors))))
    nonzero_actual = np.abs(truth) > np.finfo(float).eps
    mape = (
        float(np.mean(absolute_errors[nonzero_actual] / np.abs(truth[nonzero_actual])) * 100)
        if nonzero_actual.any()
        else float("nan")
    )
    denominator = np.abs(truth) + np.abs(estimate)
    valid_smape = denominator > np.finfo(float).eps
    smape = (
        float(np.mean(2 * absolute_errors[valid_smape] / denominator[valid_smape]) * 100)
        if valid_smape.any()
        else 0.0
    )
    total_actual = float(np.sum(np.abs(truth)))
    wape = float(np.sum(absolute_errors) / total_actual * 100) if total_actual else float("nan")
    return {"mae": mae, "rmse": rmse, "mape": mape, "smape": smape, "wape": wape}
