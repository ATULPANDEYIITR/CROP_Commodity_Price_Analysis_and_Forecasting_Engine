"""Deterministic synthetic data for a reproducible product demonstration."""

from __future__ import annotations

import numpy as np
import pandas as pd


_BASE_PRICES = {
    "Rice": 2850.0,
    "Wheat": 2320.0,
    "Maize": 2050.0,
    "Potato": 1450.0,
    "Tomato": 2150.0,
}
_MARKET_FACTORS = {"Lucknow": 1.00, "Kanpur": 0.97, "Varanasi": 1.04}
_SEASONAL_AMPLITUDE = {"Rice": 0.07, "Wheat": 0.05, "Maize": 0.09, "Potato": 0.18, "Tomato": 0.24}


def generate_demo_data(seed: int = 42, periods: int = 84) -> pd.DataFrame:
    """Generate monthly synthetic observations; values are not actual mandi prices."""
    if periods < 6 or periods > 240:
        raise ValueError("periods must be between 6 and 240 monthly observations.")
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2019-01-01", periods=periods, freq="MS")
    records: list[dict[str, object]] = []
    for commodity, base in _BASE_PRICES.items():
        amplitude = _SEASONAL_AMPLITUDE[commodity]
        for market, factor in _MARKET_FACTORS.items():
            phase = (list(_MARKET_FACTORS).index(market) * np.pi / 5) + (
                list(_BASE_PRICES).index(commodity) * np.pi / 7
            )
            for index, date in enumerate(dates):
                seasonal = amplitude * np.sin((2 * np.pi * index / 12) + phase)
                trend = 1 + (0.0035 * index)
                noise = rng.normal(0, 0.018)
                price = max(100.0, base * factor * trend * (1 + seasonal + noise))
                records.append(
                    {
                        "date": date,
                        "commodity": commodity,
                        "market": market,
                        "price": round(float(price), 2),
                        "unit": "INR/quintal",
                        "source": "synthetic_demo",
                    }
                )
    return pd.DataFrame.from_records(records)
