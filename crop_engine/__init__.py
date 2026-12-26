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
from crop_engine.market_linkage import (
    build_market_linkage_scorecard,
    build_market_pair_history,
)
from crop_engine.reporting import build_forecast_audit_report, write_forecast_audit_report
from crop_engine.sample_data import generate_demo_data
from crop_engine.scenarios import SCENARIO_PROFILES, simulate_price_scenarios

__all__ = [
    "DataValidationError",
    "ForecastResult",
    "SCENARIO_PROFILES",
    "build_market_linkage_scorecard",
    "build_market_pair_history",
    "build_market_scorecard",
    "build_price_analytics",
    "build_forecast_audit_report",
    "detect_price_anomalies",
    "forecast_prices",
    "generate_demo_data",
    "normalize_price_data",
    "read_price_csv",
    "rolling_origin_backtest",
    "simulate_price_scenarios",
    "write_forecast_audit_report",
]

__version__ = "1.5.0"
