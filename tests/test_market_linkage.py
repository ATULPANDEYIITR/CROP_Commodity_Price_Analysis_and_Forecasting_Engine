import numpy as np
import pandas as pd
import pytest

from crop_engine.data import DataValidationError
from crop_engine.market_linkage import (
    _lead_lag_correlations,
    _market_panel,
    build_market_linkage_scorecard,
    build_market_pair_history,
)


def market_data(periods: int = 36) -> pd.DataFrame:
    dates = pd.date_range("2023-01-01", periods=periods, freq="MS")
    returns_a = np.array([0.01, -0.02, 0.03, 0.00, 0.02, -0.01] * 6)[:periods]
    returns_b = np.roll(returns_a, 1)
    prices_a = 2000 * np.cumprod(1 + returns_a)
    prices_b = 2100 * np.cumprod(1 + returns_b)
    rows = []
    for market, values in (
        ("Alpha", prices_a),
        ("Beta", prices_b),
        ("Gamma", prices_a * 1.08),
    ):
        rows.extend(
            {
                "date": date,
                "commodity": "Wheat",
                "market": market,
                "price": float(value),
                "unit": "INR/quintal",
            }
            for date, value in zip(dates, values, strict=True)
        )
    return pd.DataFrame(rows)


def test_scorecard_compares_each_market_pair_and_keeps_common_coverage() -> None:
    result = build_market_linkage_scorecard(
        market_data(), "Wheat", "INR/quintal", frequency="MS", window=6, max_lag=2
    )
    assert len(result) == 3
    assert set(result["market_a"]) | set(result["market_b"]) == {"Alpha", "Beta", "Gamma"}
    assert (result["shared_price_periods"] == 36).all()
    assert result["latest_common_date"].eq("2025-12-01").all()
    assert result["return_correlation"].between(-1, 1).all()
    assert (result["strongest_lead_lag_observations"] >= 6).all()


def test_pair_history_does_not_fill_missing_market_prices() -> None:
    data = market_data()
    data = data.loc[~((data["market"] == "Beta") & (data["date"] == pd.Timestamp("2024-01-01")))]
    history = build_market_pair_history(
        data, "Wheat", "INR/quintal", "Alpha", "Beta", frequency="MS", window=4
    )
    assert len(history) == 35
    assert pd.Timestamp("2024-01-01") not in set(history["date"])
    january_return = history.loc[
        history["date"].eq(pd.Timestamp("2024-02-01")), "market_a_return_pct"
    ].iloc[0]
    assert np.isnan(january_return)


def test_linkage_rejects_insufficient_markets_or_unknown_series() -> None:
    with pytest.raises(DataValidationError, match="No observations"):
        build_market_linkage_scorecard(market_data(), "Rice", "INR/quintal")
    with pytest.raises(DataValidationError, match="At least two markets"):
        build_market_linkage_scorecard(
            market_data().loc[lambda frame: frame["market"].eq("Alpha")],
            "Wheat",
            "INR/quintal",
        )


def test_linkage_validates_controls_and_pair_selection() -> None:
    data = market_data()
    with pytest.raises(ValueError, match="window"):
        build_market_linkage_scorecard(data, "Wheat", "INR/quintal", window=1)
    with pytest.raises(ValueError, match="max_lag"):
        build_market_linkage_scorecard(data, "Wheat", "INR/quintal", max_lag=20)
    with pytest.raises(ValueError, match="different markets"):
        build_market_pair_history(data, "Wheat", "INR/quintal", "Alpha", "Alpha")


def test_positive_lag_means_market_a_leads_market_b() -> None:
    rng = np.random.default_rng(19)
    dates = pd.date_range("2020-01-01", periods=72, freq="MS")
    returns_a = rng.normal(0.0, 0.025, size=len(dates))
    returns_b = np.concatenate(([0.0], returns_a[:-1]))
    prices_a = 1500.0 * np.cumprod(1.0 + returns_a)
    prices_b = 1600.0 * np.cumprod(1.0 + returns_b)
    records = []
    for market, prices_for_market in (("Alpha", prices_a), ("Beta", prices_b)):
        records.extend(
            {
                "date": date,
                "commodity": "Wheat",
                "market": market,
                "price": float(price),
                "unit": "INR/quintal",
            }
            for date, price in zip(dates, prices_for_market, strict=True)
        )
    result = build_market_linkage_scorecard(
        pd.DataFrame(records),
        "Wheat",
        "INR/quintal",
        frequency="MS",
        max_lag=2,
    )
    pair = result.iloc[0]
    assert pair["market_a"] == "Alpha"
    assert pair["market_b"] == "Beta"
    assert pair["strongest_lead_lag_periods"] == 1
    assert pair["lead_lag_direction"] == "Alpha leads Beta"
    assert pair["strongest_lead_lag_observations"] >= 6


def test_lag_candidates_below_minimum_pair_count_are_excluded() -> None:
    dates = pd.date_range("2024-01-01", periods=9, freq="MS")
    returns_a = np.array([0.01, 0.03, -0.02, 0.04, 0.05, -0.01, 0.02, -0.03])
    returns_b = np.array([0.06, -0.04, 0.03, 0.02, *returns_a[:4]])
    prices_a = np.concatenate(([1000.0], 1000.0 * np.cumprod(1.0 + returns_a)))
    prices_b = np.concatenate(([1100.0], 1100.0 * np.cumprod(1.0 + returns_b)))
    records = []
    for market, prices_for_market in (("Alpha", prices_a), ("Beta", prices_b)):
        records.extend(
            {
                "date": date,
                "commodity": "Wheat",
                "market": market,
                "price": float(price),
                "unit": "INR/quintal",
            }
            for date, price in zip(dates, prices_for_market, strict=True)
        )
    result = build_market_linkage_scorecard(
        pd.DataFrame(records),
        "Wheat",
        "INR/quintal",
        max_lag=4,
        min_observations=6,
    )
    pair = result.iloc[0]
    # Four-period offsets have only four valid pairs and must not qualify.
    assert abs(pair["strongest_lead_lag_periods"]) <= 2
    assert pair["strongest_lead_lag_observations"] >= 6


def test_lag_analysis_preserves_gaps_on_the_regular_calendar_grid() -> None:
    data = market_data(periods=36)
    data = data.loc[
        ~((data["market"] == "Beta") & (data["date"] == pd.Timestamp("2024-01-01")))
    ]
    panel = _market_panel(data, "Wheat", "INR/quintal", "MS")
    regular_returns = panel.pct_change(fill_method=None) * 100
    expected = _lead_lag_correlations(regular_returns, "Alpha", "Beta", 2, 6)
    result = build_market_linkage_scorecard(
        data,
        "Wheat",
        "INR/quintal",
        frequency="MS",
        max_lag=2,
        min_observations=6,
    )
    pair = result.loc[
        result["market_a"].eq("Alpha") & result["market_b"].eq("Beta")
    ].iloc[0]
    chosen = max(expected, key=lambda item: abs(item[1]))
    assert pair["strongest_lead_lag_periods"] == chosen[0]
    assert pair["strongest_lead_lag_observations"] == chosen[2]
