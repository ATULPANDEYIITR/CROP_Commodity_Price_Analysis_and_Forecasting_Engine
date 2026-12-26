## 1.5.0 (unreleased) - 2026-12-26

### Added
- Named-user authentication using Streamlit native OIDC with issuer/subject mapping, verified-email checks, and token timestamp validation.
- PostgreSQL-backed user registry, role assignments, account enable/disable controls, and pending-user provisioning.
- Role-based investigation cases with ownership and assignment visibility, status/priority lifecycle, investigator assignment, notes, and case-event audit history.
- SQLAlchemy models, Alembic migration, PostgreSQL session management, and optimistic concurrency versioning for case updates.
- Separate PostgreSQL owner/migration and restricted runtime database accounts.
- Docker Compose PostgreSQL service with persistent storage and migration-before-app startup.
- PostgreSQL migration/runtime-role integration checks in the Python CI matrix.

### Security
- Fail closed when OIDC or PostgreSQL is not configured.
- Require an explicit development-only environment flag for authentication bypass; case management remains disabled in bypass mode.
- Prevent open self-registration, block disabled accounts, and protect the last enabled administrator.
- Enforce case permissions within service functions, not only in the Streamlit UI.

### Scope
- Case file attachments and evidence uploads are not implemented.
- A production identity-provider tenant, credentials, cloud database, public hostname, TLS certificate, or public app deployment are not provisioned by this release.

## 1.4.0 (unreleased) - 2026-12-26

### Added
- Bounded CSV ingestion for interactive uploads with a configurable byte limit and consistent validation errors.
- Spreadsheet-formula neutralization for CSV downloads while retaining numeric columns.
- A non-root, read-only container image with a local-only default port binding and health check.
- Container smoke-test CI, deployment guidance, architecture notes, security guidance, and dependency update automation.

### Fixed
- Route both dashboard upload paths through the shared validated CSV reader.
- Apply safe CSV serialization to dashboard forecast, market scorecard, market-linkage, and scenario downloads.

### Security
- Make Streamlit CORS and XSRF protections explicit in application configuration.
- Keep confidential data, environment files, and Streamlit credentials out of the container build context.

## 1.3.1 (unreleased) - 2026-12-26

### Fixed
- Preserve the complete regular calendar grid when estimating cross-market lead/lag correlations, so missing periods cannot be compressed into false adjacent observations.
- Require the configured minimum number of valid aligned return pairs for every candidate lag.
- Report the observation count for the selected lag and distinguish insufficient aligned data from a zero-lag result.

### Added
- Regression tests for gapped market histories and under-sampled lag candidates.

## 1.3.0 (unreleased) - 2026-12-24

### Added
- Pairwise market-linkage scorecards for a single commodity and identical price unit.
- Shared-observation alignment, price and return correlation, rolling return correlation, relative price spreads, and exploratory lead/lag screening.
- A separate Streamlit decision-intelligence page with market-pair charts and forecast scenario controls.
- A deterministic scenario simulator with one-time, persistent, ramp, and decay percentage-shock profiles.
- CLI scenario export through --scenario-pct, --scenario-profile, and --scenario-output.
- Regression tests for market pair alignment, lead/lag direction, scenario profiles, input validation, and CLI export.

### Notes
- Lead/lag correlations are exploratory descriptive statistics, not causal transmission estimates.
- Relative market spreads are not arbitrage signals; transport, quality, tax, timing, and transaction costs are not modelled.
- Scenario shocks are independent percentage adjustments to baseline forecast values, not compounded economic or supply-demand simulations.
- No live market-data connector or external source validation is introduced.

# Changelog

## 1.2.0 (unreleased) - 2026-12-24

### Added
- Privacy-conscious JSON forecast audit reports with deterministic run IDs and SHA-256 normalized-dataset fingerprints.
- Audit evidence for configuration, source labels, holdout metrics, rolling-origin folds, validation predictions, forecasts, and warnings.
- Dashboard audit-report download and CLI report-json output.
- Audit report tests for stable run IDs, changed-input fingerprints, and atomic JSON output.

### Notes
- Audit reports exclude original uploaded rows and do not establish source authenticity.
- No Git release tag or hosted deployment has been created.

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

## 1.0.0 - 2026-12-24

### Added
- Validated CSV ingestion with common crop-market column aliases and explicit unit handling.
- Deterministic synthetic demo data, baseline forecasting, chronological holdout metrics, and a CLI.
- Streamlit dashboard, Python package metadata, tests, and GitHub Actions CI.
- Setup, data-contract, methodology, deployment, and troubleshooting documentation.
