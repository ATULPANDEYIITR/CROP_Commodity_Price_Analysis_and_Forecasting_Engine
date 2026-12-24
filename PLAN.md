# Project plan

## Definition of done

- [x] Preserve the original repository state before implementation.
- [x] Replace the placeholder entry point with a working crop-price analysis application.
- [x] Define a canonical price schema and explicit validation failures.
- [x] Support common crop / mandi CSV column aliases and optional price units.
- [x] Provide deterministic synthetic demo data with an explicit synthetic-data warning.
- [x] Implement interpretable baseline forecasts and chronological holdout evaluation.
- [x] Expose the analysis through a Streamlit dashboard and a CLI.
- [x] Add tests for valid data, invalid data, model behavior, metrics, CLI output, and dashboard rendering.
- [x] Add CI for linting, formatting, tests, and compilation on Python 3.11–3.13.
- [x] Document setup, input schema, usage, forecasting methodology, configuration, deployment, and troubleshooting.
- [x] Prepare Streamlit-compatible deployment instructions without provisioning paid infrastructure.
- [ ] Confirm the latest GitHub Actions run passes all Python versions; run 51501423722 is queued.
- [ ] Complete a README-only fresh-clone install / run on a network-enabled runner; local clone was blocked by DNS resolution.
- [ ] Create a release tag when a tag-capable GitHub operation is available.

## Prioritized milestones

1. **M1 — Baseline and preservation:** verify access, capture the starting point, and inventory source and workflows. Completed.
2. **M2 — Core engine:** input normalization, validation, metrics, forecasting, synthetic data, and CLI. Completed.
3. **M3 — Product interface:** dashboard, forecast exploration, comparison, and export. Completed.
4. **M4 — Engineering quality:** tests, dependency metadata, lint configuration, and CI. Implemented; final remote CI result pending.
5. **M5 — Documentation and release readiness:** README, changelog, plan, progress log, configuration example, and deployment guidance. Completed; formal release tag is blocked by the available GitHub integration.

## Decisions

- The project remains Python-first because the starter repository contained only a minimal Python entry point and no existing frontend or service framework.
- Streamlit provides the analytical interface without introducing an unrelated frontend stack.
- Forecasting is baseline-first and interpretable. The engine does not claim live prices or calibrated prediction intervals.
- Duplicate observation keys are rejected instead of silently averaged. Units are never automatically converted.
- Synthetic demo data is labelled explicitly and is not used as evidence of market conditions.
- No live data connector, external API, database, paid service, or hosting target is invented.
