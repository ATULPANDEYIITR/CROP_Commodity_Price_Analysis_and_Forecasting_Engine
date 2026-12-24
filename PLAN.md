# Project plan

## Definition of done

- [x] Preserve the original repository state before implementation.
- [x] Replace the placeholder entry point with a working crop-price analysis application.
- [x] Define a canonical price schema and explicit validation failures.
- [x] Support common crop / mandi CSV column aliases and optional price units.
- [x] Provide deterministic synthetic demo data with an explicit synthetic-data warning.
- [x] Implement seasonal-naive, trend-seasonal, damped-trend, and moving-average models.
- [x] Implement expanding-window rolling-origin backtesting with non-overlapping test blocks.
- [x] Select Auto models using pooled rolling-origin MAE, with a documented short-history fallback.
- [x] Produce empirical holdout-residual bands with configurable 80%, 90%, and 95% coverage ranks.
- [x] Add descriptive price analytics, robust return anomaly flags, and same-unit market scorecards.
- [x] Expose analytics through five dashboard workspaces and CLI controls.
- [x] Generate privacy-conscious JSON forecast audit reports with deterministic run IDs and dataset fingerprints.
- [x] Add pairwise same-commodity/same-unit market linkage, rolling return correlations, relative spreads, and exploratory lead/lag diagnostics.
- [x] Add deterministic one-time, persistent, ramp, and decay price-shock scenarios with dashboard and CLI exports.
- [x] Add a dedicated multipage decision-intelligence workspace and regression tests for the new analytics.
- [x] Add tests for data validation, metrics, models, backtesting, analytics, CLI, and dashboard rendering.
- [x] Add CI for linting, formatting, tests, and compilation on Python 3.11–3.13.
- [x] Document setup, data contract, methodology, configuration, deployment, and limitations.
- [ ] Confirm the latest GitHub Actions matrix passes after the advanced release.
- [ ] Complete README-only fresh-clone install / run verification on a network-enabled runner.
- [ ] Create a release tag when a tag-capable GitHub operation is available.

## Prioritized milestones

1. **M1 — Baseline and preservation:** access, backup branch, and source inventory. Completed.
2. **M2 — Validated core engine:** input normalization, forecast metrics, initial baselines, and CLI. Completed.
3. **M3 — Product interface:** responsive dashboard, forecasts, comparison, and CSV exports. Completed.
4. **M4 — Advanced model evaluation:** Holt damped trend, expanding-window rolling backtests, and empirical residual bands. Implemented.
5. **M5 — Market intelligence:** return volatility, drawdown, robust anomaly review, and comparable market scorecards. Implemented.
6. **M6 — Engineering quality and release:** regression coverage, CI, documentation, and fresh-clone verification. Advanced tests, JSON audit reports, and docs added; remote CI result pending.
7. **M7 — Market linkage and scenario stress testing:** pairwise market co-movement, lead/lag screening, transparent price-shock paths, dashboard and CLI exports. Implemented; remote CI verification pending.

## Methodological decisions

- Forecast one commodity, market, and price unit at a time. Units are never automatically converted.
- Auto selection uses pooled rolling-origin MAE across sequential non-overlapping test blocks when sufficient history exists; short histories use a chronological holdout fallback.
- The final chronological holdout is retained separately for reported holdout diagnostics and empirical residual bands.
- Empirical bands are not guaranteed prediction intervals under serial dependence or structural market changes.
- Anomaly flags identify unusual period returns for review; they do not establish data error, fraud, or causation.
- Cross-market scorecards and pairwise linkage require the same commodity and price unit. Pairwise linkage uses only dates observed in both markets; it does not forward-fill gaps.
- Lead/lag correlations are descriptive screens and do not establish causal price transmission.
- Scenario shocks are independent percentage adjustments to baseline forecast values and do not represent estimated supply-demand elasticities or shock probabilities.
- Synthetic demonstration values are explicitly labeled and never represented as live observations.
- No live data feed, external API, database, paid service, or hosting target is assumed.
