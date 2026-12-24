# Changelog

## 1.1.0 - 2026-12-24

### Added
- Holt damped-trend forecasting with a compact deterministic smoothing-parameter grid.
- Expanding-window rolling-origin backtesting over non-overlapping test folds.
- Automatic model selection using pooled rolling-origin MAE, with a short-history chronological-holdout fallback.
- Empirical absolute-holdout-residual bands with configurable 80%, 90%, and 95% coverage ranks.
- Price analytics for momentum, moving averages, return volatility, coefficient of variation, and drawdown.
- Modified robust z-score anomaly review over period returns.
- Same-commodity, same-unit cross-market scorecards.
- Five dashboard workspaces: executive overview, forecast lab, rolling backtesting, market intelligence, and data quality.
- CLI interval-coverage control and rolling-origin evaluation summary.

### Notes
- Empirical residual bands are not guaranteed prediction intervals under structural change or serial dependence.
- Anomaly flags are review indicators, not conclusions about data quality or causation.
- Demo data remains synthetic and is not a live mandi feed.
- CI and deployment status remain separately recorded in `PROGRESS.md`.
