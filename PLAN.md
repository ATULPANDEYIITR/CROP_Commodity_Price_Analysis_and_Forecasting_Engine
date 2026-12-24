# Project plan

## Definition of done

- [x] Preserve the original repository state before edits.
- [x] Define a canonical price schema and explicit validation failures.
- [x] Support common crop / mandi CSV column aliases and optional units.
- [x] Provide deterministic synthetic demo data with an explicit synthetic-data warning.
- [x] Implement interpretable baseline forecasts and chronological holdout evaluation.
- [x] Expose the analysis through a responsive Streamlit dashboard and CLI.
- [x] Add unit and CLI tests for valid inputs, invalid inputs, model behavior, and metrics.
- [x] Add CI for lint, formatting, tests, and compilation.
- [x] Document setup, schema, methods, configuration, deployment, and limitations.
- [ ] Confirm GitHub Actions passes on all configured Python versions.
- [ ] Perform a fresh-clone install / run verification on a network-enabled host.
- [ ] Deploy to a hosting provider only when an existing configured target and credentials are available.

## Milestones

1. **M1 - Repository baseline and preservation**: verify permissions, capture the starting commit, inventory source and workflows.
2. **M2 - Core engine**: input normalization, validation, series selection, metrics, forecasting, synthetic demo data.
3. **M3 - Product interface**: dashboard, forecast exploration, export, CLI.
4. **M4 - Engineering quality**: tests, lint rules, dependency metadata, CI.
5. **M5 - Documentation and release readiness**: README, changelog, progress log, configuration example, final verification.

## Decisions

- The project remains Python-first because the repository is a minimal Python starter with no existing frontend or service framework.
- Streamlit provides the analytical interface without creating an unrelated frontend stack.
- Forecasting is intentionally baseline-first and interpretable. The engine never labels synthetic values as observed market prices.
- Duplicate observation keys are rejected instead of silently averaged. Units are never automatically converted.
- No live Agmarknet integration, paid service, database, public hosting, or external credentials are assumed.
