"""Convenience operations for selecting a single forecastable price series."""

from __future__ import annotations

import pandas as pd

from crop_engine.data import DataValidationError, normalize_price_data
from crop_engine.forecasting import ForecastResult, forecast_prices


def select_price_series(
    data: pd.DataFrame,
    commodity: str,
    market: str,
    unit: str | None = None,
) -> pd.DataFrame:
    """Select one commodity-market series, optionally restricted to a price unit."""
    clean = normalize_price_data(data)
    selected = clean.loc[
        clean["commodity"].eq(commodity) & clean["market"].eq(market)
    ].copy()
    if unit is not None:
        selected = selected.loc[selected["unit"].eq(unit)].copy()
    available_units = selected["unit"].dropna().unique().tolist()
    if not available_units:
        raise DataValidationError(
            f"No observations found for commodity '{commodity}' in market '{market}'."
        )
    if len(available_units) > 1:
        raise DataValidationError(
            "The selected series contains multiple units. Choose one unit before forecasting."
        )
    return selected.reset_index(drop=True)


def run_forecast(
    data: pd.DataFrame,
    commodity: str,
    market: str,
    horizon: int = 6,
    frequency: str = "MS",
    model: str = "Auto",
    unit: str | None = None,
    interval_coverage: float = 0.8,
) -> ForecastResult:
    """Select a single comparable series and produce its forecast."""
    selected = select_price_series(data, commodity, market, unit)
    return forecast_prices(
        selected,
        horizon=horizon,
        frequency=frequency,
        model=model,
        interval_coverage=interval_coverage,
    )
