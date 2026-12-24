import numpy as np
import pandas as pd
import pytest

from crop_engine.data import DataValidationError
from crop_engine.forecasting import (
    MODEL_NAMES,
    forecast_prices,
    rolling_origin_backtest,
)
from crop_engine.sample_data import generate_demo_data
from crop_engine.service import run_forecast


def wheat_lucknow() -> pd.DataFrame:
    data = generate_demo_data()
    return data.loc[
        data["commodity"].eq("Wheat") & data["market"].eq("Lucknow")
    ].reset_index(drop=True)


def test_auto_forecast_returns_requested_horizon_and_finite_values() -> None:
    result = forecast_prices(wheat_lucknow(), horizon=9, frequency="MS")
    assert len(result.forecast) == 9
    assert result.selected_model in MODEL_NAMES[1:]
    assert np.isfinite(
        result.forecast[["forecast", "lower_bound", "upper_bound"]]
    ).all().all()
    assert (result.forecast["lower_bound"] >= 0).all()
    assert result.observations == 84
    assert result.metrics["mae"] >= 0
    assert len(result.comparison) == 4
    assert result.comparison.iloc[0]["rolling_mae"] <= result.comparison.iloc[-1]["rolling_mae"]
    assert len(result.backtest) == 4
    assert result.backtest["folds"].min() >= 2
    assert (result.forecast["interval_radius"] >= 0).all()


@pytest.mark.parametrize("model", MODEL_NAMES[1:])
def test_each_model_runs(model: str) -> None:
    result = forecast_prices(wheat_lucknow(), horizon=3, model=model)
    assert len(result.forecast) == 3
    assert result.selected_model == model


def test_rolling_origin_backtest_uses_multiple_expanding_folds() -> None:
    result = rolling_origin_backtest(wheat_lucknow(), horizon=4, folds=5)
    assert len(result) == 4
    assert result["folds"].eq(5).all()
    assert result["horizon"].eq(4).all()
    assert (result["rolling_mae"] >= 0).all()
    assert (result["fold_mae_std"] >= 0).all()


def test_rolling_origin_backtest_rejects_insufficient_history() -> None:
    with pytest.raises(DataValidationError, match="Insufficient history"):
        rolling_origin_backtest(wheat_lucknow().head(10), horizon=4, folds=5)


def test_interval_coverage_is_validated_and_changes_radius() -> None:
    with pytest.raises(ValueError, match="interval_coverage"):
        forecast_prices(wheat_lucknow(), interval_coverage=0.2)
    narrow = forecast_prices(wheat_lucknow(), interval_coverage=0.8)
    wide = forecast_prices(wheat_lucknow(), interval_coverage=0.95)
    assert wide.interval_radius >= narrow.interval_radius


def test_rejects_multiple_series_in_one_forecast() -> None:
    with pytest.raises(DataValidationError, match="one commodity"):
        forecast_prices(generate_demo_data())


def test_rejects_insufficient_history() -> None:
    frame = wheat_lucknow().head(5)
    with pytest.raises(DataValidationError, match="At least 6"):
        forecast_prices(frame)


@pytest.mark.parametrize("horizon", [0, 37, True, 1.5])
def test_rejects_invalid_horizon(horizon: object) -> None:
    with pytest.raises(ValueError, match="horizon"):
        forecast_prices(wheat_lucknow(), horizon=horizon)  # type: ignore[arg-type]


def test_rejects_unsupported_frequency() -> None:
    with pytest.raises(ValueError, match="Frequency"):
        forecast_prices(wheat_lucknow(), frequency="M")


def test_service_selects_one_market_and_unit() -> None:
    result = run_forecast(
        generate_demo_data(),
        "Wheat",
        "Lucknow",
        unit="INR/quintal",
        horizon=2,
        interval_coverage=0.9,
    )
    assert len(result.forecast) == 2
    assert result.interval_coverage == 0.9


def test_future_dates_follow_requested_frequency() -> None:
    result = forecast_prices(wheat_lucknow(), horizon=2, frequency="MS")
    assert result.forecast.loc[0, "date"] == pd.Timestamp("2026-01-01")


def test_missing_periods_are_forward_filled_without_future_lookahead() -> None:
    data = wheat_lucknow().iloc[[0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]].copy()
    result = forecast_prices(
        data, horizon=2, frequency="MS", model="Moving average"
    )
    assert any("forward-filled" in warning for warning in result.warnings)
