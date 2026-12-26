"""Pairwise market-linkage diagnostics for comparable commodity-price series."""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from crop_engine.data import DataValidationError, normalize_price_data

_ALLOWED_FREQUENCIES = {"D", "W-SUN", "MS", "QS"}


def _validate_controls(frequency: str, window: int, max_lag: int, min_observations: int) -> None:
    if frequency not in _ALLOWED_FREQUENCIES:
        raise ValueError("frequency must be one of D, W-SUN, MS, or QS.")
    if not isinstance(window, int) or isinstance(window, bool) or not 2 <= window <= 24:
        raise ValueError("window must be an integer between 2 and 24.")
    if not isinstance(max_lag, int) or isinstance(max_lag, bool) or not 0 <= max_lag <= 12:
        raise ValueError("max_lag must be an integer between 0 and 12.")
    if (
        not isinstance(min_observations, int)
        or isinstance(min_observations, bool)
        or not 4 <= min_observations <= 10000
    ):
        raise ValueError("min_observations must be an integer between 4 and 10000.")


def _market_panel(
    data: pd.DataFrame,
    commodity: str,
    unit: str,
    frequency: str,
) -> pd.DataFrame:
    clean = normalize_price_data(data)
    selected = clean.loc[clean["commodity"].eq(commodity) & clean["unit"].eq(unit)]
    if selected.empty:
        raise DataValidationError(f"No observations found for {commodity} with price unit {unit}.")
    series: dict[str, pd.Series] = {}
    for market, market_data in selected.groupby("market", sort=True):
        grouped = market_data.set_index("date")["price"].sort_index().resample(frequency).mean()
        series[str(market)] = grouped
    panel = pd.concat(series, axis=1).sort_index()
    if panel.shape[1] < 2:
        raise DataValidationError("At least two markets are required for linkage analysis.")
    # Reindex explicitly so lag offsets always represent calendar periods, including
    # periods where every selected market has a missing observation.
    full_index = pd.date_range(panel.index.min(), panel.index.max(), freq=frequency)
    return panel.reindex(full_index)


def _lead_lag_correlations(
    returns: pd.DataFrame,
    market_a: str,
    market_b: str,
    max_lag: int,
    min_observations: int,
) -> list[tuple[int, float, int]]:
    """Return lag, correlation, and valid-pair count on the uncompressed time grid."""
    left = returns[market_a].to_numpy(dtype=float)
    right = returns[market_b].to_numpy(dtype=float)
    correlations: list[tuple[int, float, int]] = []
    for lag in range(-max_lag, max_lag + 1):
        if lag > 0:
            a_values, b_values = left[:-lag], right[lag:]
        elif lag < 0:
            shift = abs(lag)
            a_values, b_values = left[shift:], right[:-shift]
        else:
            a_values, b_values = left, right
        # Keep missing calendar periods in place. Dropping them before shifting would
        # turn non-adjacent observations into apparently adjacent periods.
        paired = pd.DataFrame({"market_a": a_values, "market_b": b_values})
        paired = paired.replace([np.inf, -np.inf], np.nan).dropna()
        if len(paired) < min_observations:
            continue
        correlation = float(paired["market_a"].corr(paired["market_b"]))
        if np.isfinite(correlation):
            correlations.append((lag, correlation, len(paired)))
    return correlations


def _pair_history(
    panel: pd.DataFrame,
    market_a: str,
    market_b: str,
    window: int,
) -> pd.DataFrame:
    if market_a == market_b:
        raise ValueError("Choose two different markets.")
    missing = {market_a, market_b}.difference(panel.columns)
    if missing:
        raise DataValidationError(f"Unknown market(s): {', '.join(sorted(missing))}.")
    paired_prices = panel[[market_a, market_b]].dropna()
    if len(paired_prices) < 2:
        raise DataValidationError("The selected markets have fewer than two shared price periods.")
    # Calculate returns on the full regular panel before selecting complete pairs.
    # This prevents a missing month from turning a multi-month move into a one-period return.
    panel_returns = panel[[market_a, market_b]].pct_change(fill_method=None) * 100
    shared_now = panel[[market_a, market_b]].notna().all(axis=1)
    shared_previous = panel[[market_a, market_b]].shift(1).notna().all(axis=1)
    valid_pair_returns = shared_now & shared_previous
    returns = panel_returns.where(valid_pair_returns).loc[paired_prices.index]
    relative_spread = (paired_prices[market_a] / paired_prices[market_b] - 1) * 100
    rolling_correlation = (
        returns[market_a].rolling(window=window, min_periods=window).corr(returns[market_b])
    )
    return pd.DataFrame(
        {
            "date": paired_prices.index,
            "market_a_price": paired_prices[market_a].to_numpy(dtype=float),
            "market_b_price": paired_prices[market_b].to_numpy(dtype=float),
            "market_a_return_pct": returns[market_a].to_numpy(dtype=float),
            "market_b_return_pct": returns[market_b].to_numpy(dtype=float),
            "relative_spread_pct": relative_spread.to_numpy(dtype=float),
            "rolling_return_correlation": rolling_correlation.to_numpy(dtype=float),
        }
    )


def build_market_pair_history(
    data: pd.DataFrame,
    commodity: str,
    unit: str,
    market_a: str,
    market_b: str,
    frequency: str = "MS",
    window: int = 6,
) -> pd.DataFrame:
    """Return aligned prices, returns, relative spread, and rolling correlation.

    Missing market-period prices are not forward-filled. Only dates with observed
    prices in both selected markets are retained for pairwise diagnostics.
    """
    _validate_controls(frequency, window, 0, 4)
    panel = _market_panel(data, commodity, unit, frequency)
    return _pair_history(panel, market_a, market_b, window)


def build_market_linkage_scorecard(
    data: pd.DataFrame,
    commodity: str,
    unit: str,
    frequency: str = "MS",
    window: int = 6,
    max_lag: int = 3,
    min_observations: int = 6,
) -> pd.DataFrame:
    """Compare pairwise market co-movement and exploratory lead/lag structure.

    Positive lead/lag periods mean market A's returns correlate most strongly
    with market B's later returns. Negative values indicate market B leads A.
    Each candidate lag must have at least the configured minimum aligned return
    pairs. Missing periods remain on the regular calendar grid. These statistics
    are descriptive and do not establish causality or arbitrage.
    """
    _validate_controls(frequency, window, max_lag, min_observations)
    panel = _market_panel(data, commodity, unit, frequency)
    # Compute once on the complete regular grid. Do not derive lag candidates from
    # _pair_history(), which intentionally removes periods without two observed prices.
    regular_returns = panel.pct_change(fill_method=None) * 100
    rows: list[dict[str, float | int | str]] = []
    for market_a, market_b in combinations(panel.columns.tolist(), 2):
        history = _pair_history(panel, market_a, market_b, window)
        return_panel = history[["market_a_return_pct", "market_b_return_pct"]].copy()
        return_panel.columns = [market_a, market_b]
        returns = return_panel.dropna()
        if len(returns) < min_observations:
            continue
        price_correlation = float(history["market_a_price"].corr(history["market_b_price"]))
        return_correlation = float(returns[market_a].corr(returns[market_b]))
        rolling_values = history["rolling_return_correlation"].dropna()
        lag_results = _lead_lag_correlations(
            regular_returns, market_a, market_b, max_lag, min_observations
        )
        if lag_results:
            strongest_lag, strongest_correlation, lag_observations = max(
                lag_results, key=lambda item: abs(item[1])
            )
            direction = (
                f"{market_a} leads {market_b}"
                if strongest_lag > 0
                else f"{market_b} leads {market_a}"
                if strongest_lag < 0
                else "Contemporaneous / no lag"
            )
        else:
            strongest_lag, strongest_correlation, lag_observations = 0, float("nan"), 0
            direction = "Insufficient aligned observations"
        latest = history.iloc[-1]
        rows.append(
            {
                "market_a": market_a,
                "market_b": market_b,
                "shared_price_periods": int(len(history)),
                "return_observations": int(len(returns)),
                "latest_common_date": pd.Timestamp(latest["date"]).strftime("%Y-%m-%d"),
                "market_a_latest_price": float(latest["market_a_price"]),
                "market_b_latest_price": float(latest["market_b_price"]),
                "relative_spread_pct": float(latest["relative_spread_pct"]),
                "price_correlation": price_correlation,
                "return_correlation": return_correlation,
                "latest_rolling_return_correlation": (
                    float(rolling_values.iloc[-1]) if not rolling_values.empty else float("nan")
                ),
                "strongest_lead_lag_periods": int(strongest_lag),
                "strongest_lead_lag_correlation": strongest_correlation,
                "strongest_lead_lag_observations": int(lag_observations),
                "lead_lag_direction": direction,
            }
        )
    if not rows:
        raise DataValidationError(
            "No market pairs have enough shared observations for linkage analysis. "
            f"At least {min_observations} paired returns are required."
        )
    return (
        pd.DataFrame(rows)
        .assign(_absolute_return_correlation=lambda frame: frame["return_correlation"].abs())
        .sort_values("_absolute_return_correlation", ascending=False, kind="stable")
        .drop(columns="_absolute_return_correlation")
        .reset_index(drop=True)
    )
