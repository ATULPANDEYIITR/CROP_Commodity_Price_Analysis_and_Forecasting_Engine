# CROP | Commodity Price Analysis and Forecasting Engine

A named-user agricultural market intelligence application for validating crop-price observations, exploring market history, comparing transparent time-series baselines, managing investigation cases, and exporting reproducible forecasts. The product includes a Streamlit dashboard, OpenID Connect sign-in, PostgreSQL-backed role-based case management, and a command-line interface for repeatable CSV workflows.

> **Data integrity notice:** the built-in dataset is synthetic demonstration data. It is not sourced from Agmarknet or a live mandi feed. Do not use demo values for procurement, trading, or operational decisions. Upload verified observations with documented provenance before interpreting forecasts.

## Capabilities

- Import CSV observations using canonical fields or common Agmarknet-style aliases, with a 25 MB interactive upload limit and shared validation.
- Validate dates, labels, positive finite prices, units, and duplicate observations.
- Select a single crop, market, and price unit for each forecast.
- Aggregate observations to daily, weekly, monthly, or quarterly frequency.
- Compare seasonal-naive, trend-plus-seasonality, Holt damped-trend, and moving-average baselines.
- Select the best baseline using expanding-window rolling-origin MAE without shuffling.
- Evaluate models across sequential, non-overlapping test folds and retain fold-to-fold error dispersion.
- Report holdout and pooled rolling-origin MAE, RMSE, MAPE, sMAPE, and WAPE.
- Build price momentum, moving-average, return-volatility, coefficient-of-variation, and drawdown diagnostics.
- Flag unusual period returns with a modified robust z-score for analyst review.
- Compare same-commodity, same-unit market scorecards.
- Choose empirical residual-band coverage (80%, 90%, or 95%) and download spreadsheet-safe CSV exports.
- Run repeatable forecasts from scripts or the command line.
- Authenticate named users through an OIDC identity provider and enforce PostgreSQL-backed roles.
- Register investigation cases, assign investigators, record notes, and retain a case-event audit history.

## Quick start

Python 3.11 or newer is required.

```powershell
# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
$env:CROP_ENV = "development"
$env:CROP_AUTH_MODE = "disabled"
python -m streamlit run app.py
```

For macOS or Linux, activate the environment with `source .venv/bin/activate` after creating it. Streamlit prints the local dashboard URL when it starts. The explicit development bypass permits dashboard exploration without an OIDC provider, but disables investigation case management. For named-user authentication and PostgreSQL cases, follow [the authentication and cases guide](docs/authentication-and-cases.md). The default dataset is deterministic and synthetic so that the forecasting interface can be explored without a data connection.

## Input data contract

Upload a UTF-8 CSV containing the following fields:

| Canonical field | Accepted aliases | Meaning |
| --- | --- | --- |
| `date` | `Arrival_Date`, `price_date`, `observation_date` | Observation or arrival date |
| `commodity` | `crop`, `commodity_name` | Crop or commodity |
| `market` | `Market Name`, `mandi`, `mandi_name` | Market or mandi |
| `price` | `Modal_Price`, `modalprice`, `average_price`, `price_per_quintal` | Positive numeric price |
| `unit` (optional) | `price_unit`, `measurement_unit` | Unit such as `INR/quintal` |

Example:

```csv
date,commodity,market,price,unit
2024-01-01,Wheat,Lucknow,2250,INR/quintal
2024-02-01,Wheat,Lucknow,2310,INR/quintal
2024-03-01,Wheat,Lucknow,2285,INR/quintal
```

Validation rules:

- A forecast covers exactly one commodity, market, and unit at a time.
- Duplicate `(date, commodity, market, unit)` records are rejected. Resolve duplicates using the source's published methodology.
- Dates must be parseable; commodity and market labels cannot be blank.
- Prices must be finite numeric values greater than zero. Units are preserved and are never automatically converted.
- At least six observations are required. Multiple seasonal cycles are preferable.
- Dashboard uploads are capped at 25 MB. Uploaded files are not saved to a server-side database.

## Dashboard workflow

1. Choose the deterministic synthetic sample or upload a CSV.
2. Select the crop, mandi, unit, aggregation frequency, forecast horizon, model, and empirical residual-band coverage.
3. Review the executive overview, risk indicators, forecast lab, holdout diagnostics, and model benchmark.
4. Inspect expanding-window rolling backtests, cross-market scorecards, and robust anomaly flags.
5. Export forecasts and market scorecards as CSV.

The dashboard labels synthetic data explicitly. The chart's forecast band is an indicative residual-based range, not a calibrated probabilistic interval.

## Command-line usage

Forecast the built-in sample and save a reproducible audit report:

```bash
python main.py --commodity Wheat --market Lucknow --horizon 6 --frequency MS --model Auto --interval-coverage 0.9 --output forecast.csv --report-json reports/wheat_lucknow.json
```

Forecast an uploaded CSV:

```bash
python main.py --input path/to/prices.csv --commodity Wheat --market Lucknow --unit INR/quintal --horizon 6 --frequency MS --model Auto --interval-coverage 0.9 --output output/wheat_lucknow.csv
```

The CLI creates output directories when required. The optional `--report-json` argument writes a machine-readable audit report with a deterministic run ID, a SHA-256 fingerprint of the normalized dataset, the selected configuration, holdout and rolling-origin results, validation observations, forecast rows, and warnings. The report contains no original uploaded rows. Supported frequencies are `D`, `W-SUN`, `MS`, and `QS`. Supported models are `Auto`, `Seasonal naive`, `Trend + seasonality`, `Holt damped trend`, and `Moving average`. The `--interval-coverage` option accepts `0.8`, `0.9`, or `0.95`. Run `python main.py --help` for the complete options list.

## Forecasting methodology

The engine uses four interpretable baselines:

1. **Seasonal naive:** repeats the latest available seasonal cycle, or the available history when shorter than a full cycle.
2. **Trend + seasonality:** fits a least-squares trend with a small Fourier seasonal basis.
3. **Holt damped trend:** tunes a compact grid of level, trend, and damping parameters using one-step-ahead training errors, then extends the damped trend.
4. **Moving average:** carries forward the mean of a recent observation window.

**Auto selection** uses expanding-window rolling-origin evaluation when enough history exists. Each fold trains only on observations before its non-overlapping test block. The engine pools out-of-sample predictions across folds and selects the lowest rolling MAE. For short histories, it explicitly falls back to the final chronological holdout. The chosen model is refit on all available observations for the production forecast.

**Uncertainty:** the lower and upper forecast bounds use a finite-sample rank of absolute errors from the final chronological holdout. The dashboard and CLI support 80%, 90%, and 95% nominal residual bands. This is an empirical residual aid, not a guaranteed prediction interval under serial dependence, structural breaks, or market regime changes.

**Market intelligence:** price analytics include period momentum, moving averages, return volatility, coefficient of variation, and peak-to-trough drawdown. Anomaly review applies a modified robust z-score to percentage returns. Cross-market scorecards compare markets only for the same commodity and price unit; their latest observation dates can differ, so check coverage before interpreting rankings.

MAE and RMSE use the selected price unit. MAPE, sMAPE, and WAPE are percentages. Missing resample periods are forward-filled from the last known price only; interpolation is avoided because it can use future observations and leak information into the training history. This release does not model policy shocks, weather, arrivals, stock levels, transport costs, interventions, or market microstructure.

## Forecast audit report

The dashboard offers **Download forecast audit report (JSON)**, and the CLI accepts `--report-json path/to/report.json`. Each report records:

- A deterministic run ID derived from the normalized dataset fingerprint and forecast configuration.
- A SHA-256 fingerprint, row count, date coverage, source labels, and synthetic-data indicator.
- Commodity, market, unit, frequency, horizon, requested model, selected model, and interval coverage.
- Holdout metrics, rolling-origin fold results, validation predictions, forecast values, and warnings.

The report is designed for reproducibility and review. It contains summary metadata and forecast outputs, not the original uploaded rows. The fingerprint detects changes to normalized dataset content; it does not prove source authenticity or licensing.

## Architecture

```text
app.py / main.py
      |
      v
crop_engine.service
      |
      +--> crop_engine.data         CSV loading, canonicalization, validation
      +--> crop_engine.forecasting  resampling, model selection, forecast output
      +--> crop_engine.metrics      holdout and rolling evaluation metrics
      +--> crop_engine.analytics    price risk, anomaly, and market scorecards
      +--> crop_engine.reporting    SHA-256 provenance and JSON audit reports
      +--> crop_engine.auth         verified OIDC identity to named-user mapping
      +--> crop_engine.permissions  role and case-scope enforcement
      +--> crop_engine.case_service case lifecycle, notes, and event audit
      +--> crop_engine.database     PostgreSQL engine and session lifecycle
      +--> crop_engine.sample_data  deterministic synthetic demo generator

PostgreSQL / Alembic
      +--> users, investigation_cases, case_notes, case_events
```

The forecasting core is independent of Streamlit:

```python
from crop_engine import read_price_csv
from crop_engine.service import run_forecast

prices = read_price_csv("prices.csv")
result = run_forecast(
    prices,
    commodity="Wheat",
    market="Lucknow",
    unit="INR/quintal",
    horizon=6,
    frequency="MS",
    model="Auto",
)
print(result.metrics)
print(result.forecast)
```

## Setup, configuration, and security

The full application requires a PostgreSQL database and an OIDC identity provider. Configure credentials in `.env` and `.streamlit/secrets.toml`; never commit either file. The Compose profile provisions PostgreSQL, applies Alembic migrations, and uses separate owner/migration and restricted runtime database accounts. The Streamlit configuration retains a 25 MB upload cap and disables anonymous usage-stat collection.

Install application dependencies with `python -m pip install -r requirements.txt`. Install test and lint tools with `python -m pip install -r requirements-dev.txt`.

## Quality checks

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m compileall -q crop_engine app.py main.py
```

GitHub Actions runs lint, formatting, tests, and compilation on Python 3.11, 3.12, and 3.13 for pushes and pull requests to `main`.

## Deployment

See [the deployment guide](docs/deployment.md) and [authentication and case-management guide](docs/authentication-and-cases.md) for PostgreSQL-backed startup, OIDC configuration, database migrations, case RBAC, health checks, and production access-control guidance. The container runs as a non-root user, uses a read-only root filesystem, and binds to localhost by default through Compose.

The repository provides deployment configuration but does not provision an identity-provider tenant, production credentials, cloud account, DNS, TLS certificate, or public endpoint. No live deployment URL is claimed.

## Troubleshooting

- **Missing columns:** include date, commodity, market, and price; check spelling and duplicate headings.
- **Invalid date or price:** use parseable dates and finite positive numeric values; remove currency symbols from price cells.
- **Duplicate observations:** pre-aggregate according to the data source's official methodology.
- **Insufficient history:** provide at least six valid observations; a longer seasonal history is preferable.
- **Multiple units:** select one unit in the dashboard or provide `--unit` in the CLI.
- **Dashboard does not start:** activate the project environment, install `requirements.txt`, and run `python -m streamlit run app.py`.
- **Unexpected forecast:** verify frequency, unit, coverage, and outliers; compare all baselines rather than relying only on Auto.

## Scope and limitations

The current package version is `1.4.0` (development). Read [the architecture notes](docs/architecture.md) and [the security policy](SECURITY.md) before operating a hosted instance.

This repository delivers an advanced, validated baseline analytics and forecasting application with named-user OIDC authentication, PostgreSQL-backed RBAC and investigation cases. It is not a live market-data feed or a guarantee of future prices. Live Agmarknet connectors, scheduled retraining, and model-performance monitoring are not enabled or claimed.


## Advanced decision intelligence lab (1.3.0)

The Streamlit multipage navigation now includes the Advanced Decision Intelligence Lab in pages/1_Advanced_Decision_Lab.py. It adds two workspaces without changing the five core dashboards:

### Market linkage

- Build pairwise comparisons for one commodity and one identical unit.
- Align only periods where both markets have observed prices. Missing market periods are not forward-filled for linkage calculations.
- Review price-level correlation, percentage-return correlation, rolling return correlation, latest relative price spread, and exploratory lead/lag correlation.
- Positive lead/lag values mean Market A returns have their strongest correlation with later Market B returns. Negative values indicate the reverse.
- Lag candidates are evaluated on the regular calendar grid so missing periods do not become adjacent observations. Each candidate must have at least six valid aligned return pairs by default; scorecards expose the selected sample count as `strongest_lead_lag_observations` and label insufficient samples separately.
- Export the full pairwise linkage scorecard and inspect a selected pair's common history.

The relative spread is calculated as (Market A price / Market B price - 1) × 100. Correlation and lead/lag values describe co-movement only. They do not establish causality, price transmission, collusion, or arbitrage opportunities. A usable trade comparison would also require verified quality, location, arrival timing, transport, taxes, fees, and transaction costs.

### Scenario stress testing

The simulator applies a user-defined percentage shock to a baseline forecast using one of four paths:

| Profile | Application |
| --- | --- |
| one_time | Applies the shock only to the first forecast period. |
| persistent | Applies the same percentage adjustment to every forecast period. |
| ramp | Increases the shock linearly from zero to the requested percentage. |
| decay | Reduces the shock linearly from the requested percentage to zero. |

The calculation is non-compounding: each adjusted value is baseline forecast × (1 + applied shock / 100). The output preserves baseline values, applied shock percentages, adjusted prices, and absolute deltas. The Python API accepts shocks from -90% to +300%; the interactive page uses a narrower control range.

Run a scenario export from the CLI:

~~~bash
python main.py --commodity Wheat --market Lucknow --horizon 6 --scenario-pct 15 --scenario-profile persistent --scenario-output output/wheat_lucknow_scenario.csv
~~~

The scenario simulator is a sensitivity tool, not a structural supply-demand model. It does not infer policy effects, crop arrivals, weather impact, elasticity, causal transmission, likelihood, or calibrated uncertainty. Its outputs should be treated as explicit what-if assumptions.

### Python API

~~~python
from crop_engine import build_market_linkage_scorecard, simulate_price_scenarios

linkages = build_market_linkage_scorecard(
    prices,
    commodity="Wheat",
    unit="INR/quintal",
    frequency="MS",
)
scenario_paths = simulate_price_scenarios(
    result.forecast,
    {"Supply interruption": {"shock_pct": 15, "profile": "decay"}},
)
~~~

No additional third-party packages are required for these features.
