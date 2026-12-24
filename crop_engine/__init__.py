"""Public API for the CROP commodity-price intelligence engine."""

from crop_engine.analytics import (
    build_market_scorecard,
    build_price_analytics,
    detect_price_anomalies,
)
from crop_engine.data import (
    DataValidationError,
    normalize_price_data,
    read_price_csv,
)
from crop_engine.forecasting import (
    ForecastResult,
    forecast_prices,
    rolling_origin_backtest,
)
from crop_engine.sample_data import generate_demo_data

__all__ = [
    "DataValidationError",
    "ForecastResult",
    "build_market_scorecard",
    "build_price_analytics",
    "detect_price_anomalies",
    "forecast_prices",
    "generate_demo_data",
    "normalize_price_data",
    "read_price_csv",
    "rolling_origin_backtest",
]

__version__ = "1.1.0"
