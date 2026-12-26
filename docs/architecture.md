# Architecture and operational boundaries

## Runtime components

\`\`\`text
Browser
  |
  v
Streamlit application (app.py)
  |-- Workspace controls and dashboard views
  |-- Advanced Decision Intelligence page
  |
  +--> crop_engine.data
  |      CSV parsing, canonical fields, validation, optional upload byte limit
  |
  +--> crop_engine.service
  |      Select one commodity / market / unit series
  |
  +--> crop_engine.forecasting
  |      Resampling, baseline models, holdout evaluation, rolling-origin backtests
  |
  +--> crop_engine.analytics
  |      Price diagnostics, anomaly screening, market scorecards
  |
  +--> crop_engine.market_linkage
  |      Shared-period comparisons and calendar-aware lag correlations
  |
  +--> crop_engine.scenarios
  |      Deterministic, non-compounding shock paths
  |
  +--> crop_engine.reporting
  |      Dataset fingerprint and privacy-conscious JSON audit report
  |
  +--> crop_engine.exports
         Spreadsheet-safe CSV serialization
\`\`\`

The CLI in \`main.py\` and \`crop_engine.cli\` uses the same data and forecasting modules. The forecasting engine does not depend on Streamlit.

## Data flow

1. The user selects synthetic demonstration data or provides a CSV.
2. The shared data reader checks an optional byte limit, parses the CSV, maps known column aliases, validates dates and labels, requires positive finite prices, and rejects duplicate observation keys.
3. The service selects exactly one commodity, market, and price unit for forecasting.
4. The forecasting module resamples observations and compares transparent baseline models with chronological evaluation.
5. Analytics and market linkage work on the selected commodity and unit; market linkage preserves missing calendar periods during lead/lag screening.
6. Forecast and scorecard downloads use spreadsheet-safe CSV serialization. Audit JSON contains metadata and model outputs, not the raw uploaded table.

## Persistence and session model

The application is stateless. It has no SQL database, object store, user account system, or durable upload store. Uploaded data is held only in the active Streamlit session. It can be lost when the process restarts, the session expires, or the hosting platform recycles the container.

Do not treat the application as an authoritative source-data repository or a multi-user workflow system.

## Security boundaries

- CSV parsing is bounded to 25 MB on dashboard upload paths.
- User-provided text is neutralized for spreadsheet formula execution when exported as CSV.
- Streamlit CORS and XSRF protections are explicitly enabled.
- The Docker image runs as a non-root UID/GID and is designed for a read-only root filesystem.
- Compose binds to host loopback and drops Linux capabilities.
- No credentials are needed by the current application.
- Authentication, authorization, TLS termination, and network access policy must be provided by a hosting platform or protected reverse proxy before remote use.

## Forecasting interpretation

The models are transparent baselines, not a trained proprietary crop-econometric system. Automatic selection uses chronological rolling-origin MAE when sufficient history exists. Holdout residual bands are empirical diagnostics, not guaranteed probabilistic prediction intervals. Missing periods in selected forecast series are forward-filled only as documented by the engine; market-linkage calculations do not forward-fill missing market prices.

Market correlations and lead/lag values are descriptive, not causal. Scenario shock profiles are explicit sensitivity assumptions, not estimates of crop supply-demand elasticities or shock likelihoods.

## Scaling boundaries

The app recomputes analytics during Streamlit reruns. It is suitable for interactive exploratory datasets within its upload and compute limits. Before increasing concurrent users or data volume, benchmark representative datasets, consider caching deterministic computations, and introduce managed persistence and background work only when required. No throughput or latency target has been measured by this repository.
