# Changelog

## 1.0.0 (unreleased) — 2026-12-24

### Added
- Validated CSV ingestion with common Agmarknet-style column aliases and explicit unit handling.
- Deterministic synthetic demo dataset for crops and Indian markets.
- Seasonal-naive, trend-plus-seasonality, and moving-average forecasting baselines.
- Chronological holdout model selection and MAE, RMSE, MAPE, sMAPE, and WAPE reporting.
- Streamlit dashboard with data upload, filters, forecast visualization, benchmark comparison, and CSV export.
- CLI for repeatable CSV-to-forecast workflows.
- Unit, CLI, and dashboard smoke tests; Python package metadata; and GitHub Actions CI.
- Setup, data contract, methodology, deployment, troubleshooting, and limitations documentation.

### Notes
- Demo data is synthetic and is not a live mandi feed.
- The latest GitHub Actions matrix is queued; see `PROGRESS.md` for current verification status.
- No hosting provider or paid service was provisioned.
- No Git release tag has been created.
