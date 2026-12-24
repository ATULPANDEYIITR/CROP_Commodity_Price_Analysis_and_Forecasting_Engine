import pandas as pd
import pytest

from crop_engine.analytics import (
    build_market_scorecard,
    build_price_analytics,
    detect_price_anomalies,
)
from crop_engine.data import DataValidationError
from crop_engine.sample_data import generate_demo_data


def test_price_analytics_calculates_momentum_volatility_and_drawdown() -> None:
    data = generate_demo_data()
    frame, summary = build_price_analytics(
        data, "Wheat", "Lucknow", "INR/quintal", frequency="MS", window=3
    )
    assert len(frame) == 84
    assert summary["observations"] == 84
    assert summary["latest_price"] > 0
    assert summary["mean_price"] > 0
    assert summary["return_volatility_pct"] >= 0
    assert summary["max_drawdown_pct"] <= 0
    assert "moving_average" in frame
    assert "rolling_volatility_pct" in frame


def test_anomaly_detector_flags_a_large_price_move() -> None:
    dates = pd.date_range("2024-01-01", periods=20, freq="MS")
    prices = [1000 + index for index in range(19)] + [1800]
    data = pd.DataFrame(
        {
            "date": dates,
            "price": prices,
            "change_pct": pd.Series(prices).pct_change().mul(100).to_numpy(),
        }
    )
    result = detect_price_anomalies(data, threshold=3.0)
    assert result.iloc[-1]["is_anomaly"]


def test_anomaly_detector_validates_threshold_and_schema() -> None:
    with pytest.raises(ValueError, match="threshold"):
        detect_price_anomalies(pd.DataFrame(), threshold=1.0)
    with pytest.raises(ValueError, match="missing columns"):
        detect_price_anomalies(pd.DataFrame({"date": []}))


def test_market_scorecard_compares_same_commodity_and_unit() -> None:
    result = build_market_scorecard(
        generate_demo_data(), "Wheat", "INR/quintal", frequency="MS"
    )
    assert len(result) == 3
    assert set(result["market"]) == {"Lucknow", "Kanpur", "Varanasi"}
    assert result["latest_price"].is_monotonic_decreasing
    assert (result["observations"] == 84).all()


def test_market_scorecard_rejects_unknown_commodity() -> None:
    with pytest.raises(DataValidationError, match="No observations"):
        build_market_scorecard(generate_demo_data(), "Barley", "INR/quintal")


def test_price_analytics_rejects_unknown_series() -> None:
    with pytest.raises(DataValidationError, match="No observations"):
        build_price_analytics(generate_demo_data(), "Barley", "Lucknow", "INR/quintal")


def test_analytics_rejects_invalid_frequency_and_window() -> None:
    data = generate_demo_data()
    with pytest.raises(ValueError, match="frequency"):
        build_market_scorecard(data, "Wheat", "INR/quintal", frequency="M")
    with pytest.raises(ValueError, match="window"):
        build_price_analytics(
            data, "Wheat", "Lucknow", "INR/quintal", window=1
        )
