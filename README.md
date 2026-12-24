# CROP | Commodity Price Analysis and Forecasting Engine

A Python application for validating crop-price observations, exploring market history, comparing transparent time-series baselines, and exporting reproducible forecasts. The product includes an interactive Streamlit dashboard and a command-line interface for repeatable CSV workflows.

> **Data integrity notice:** the built-in dataset is synthetic demonstration data. It is not sourced from Agmarknet or a live mandi feed. Do not use demo values for procurement, trading, or operational decisions. Upload verified observations with documented provenance before interpreting forecasts.

## Capabilities

- Import CSV observations using canonical fields or common Agmarknet-style aliases.
- Validate dates, labels, positive finite prices, units, and duplicate observations.
- Select a single crop, market, and price unit for each forecast.
- Aggregate observations to daily, weekly, monthly, or quarterly frequency.
- Compare seasonal-naive, trend-plus-seasonality, and moving-average baselines.
- Select the best baseline by chronological holdout MAE without shuffling.
- Report MAE, RMSE, MAPE, sMAPE, and WAPE.
- Explore history and forecasts in a responsive dashboard and download forecast CSVs.
- Run repeatable forecasts from scripts or the command line.

## Quick start

Python 3.11 or newer is required.

```powershell
# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

For macOS or Linux, activate the environment with `source .venv/bin/activate` after creating it. Streamlit prints the local dashboard URL when it starts. The default dataset is deterministic and synthetic so that the interface can be explored without a data connection.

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
2. Select the crop, mandi, unit, aggregation frequency, forecast horizon, and forecasting approach.
3. Review the latest observation, history coverage, holdout MAE, price history, forecast, and model benchmark.
4. Export the forecast table as CSV.

The dashboard labels synthetic data explicitly. The chart's forecast band is an indicative residual-based range, not a calibrated probabilistic interval.

## Command-line usage

Forecast the built-in sample:

```bash
python main.py --commodity Wheat --market Lucknow --horizon 6 --frequency MS --model Auto --output forecast.csv
```

Forecast an uploaded CSV:

```bash
python main.py --input path/to/prices.csv --commodity Wheat --market Lucknow --unit INR/quintal --horizon 6 --frequency MS --model Auto --output output/wheat_lucknow.csv
```

The CLI creates output directories when required. Supported frequencies are `D`, `W-SUN`, `MS`, and `QS`. Supported models are `Auto`, `Seasonal naive`, `Trend + seasonality`, and `Moving average`. Run `python main.py --help` for the complete options list.

## Forecasting methodology

The engine uses three interpretable baselines:

1. **Seasonal naive:** repeats the latest available seasonal cycle, or the available history when shorter than a full cycle.
2. **Trend + seasonality:** fits a least-squares trend with a small Fourier seasonal basis.
3. **Moving average:** carries forward the mean of a recent observation window.

Auto mode reserves the final chronological portion of the aggregated series as a holdout, evaluates candidates without shuffling, and selects the lowest-MAE model. It then refits that model on all available observations. Empty resample periods are forward-filled from the last known price only; interpolation is avoided because it can use future observations and leak information into the training history.

MAE and RMSE use the selected price unit. MAPE, sMAPE, and WAPE are percentages. The forecast lower and upper bounds are a simple holdout-residual RMSE range, not a statistical prediction interval. This release does not model policy shocks, weather, arrivals, stock levels, transport costs, interventions, or market microstructure.

## Architecture

```text
app.py / main.py
      |
      v
crop_engine.service
      |
      +--> crop_engine.data         CSV loading, canonicalization, validation
      +--> crop_engine.forecasting  resampling, model selection, forecast output
      +--> crop_engine.metrics      chronological holdout metrics
      +--> crop_engine.sample_data  deterministic synthetic demo generator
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

No API key or external service is required. `.env.example` documents that no secrets are required by the current release. The Streamlit configuration sets a 25 MB upload cap and disables anonymous usage-stat collection. Keep confidential datasets and credentials out of Git; `.gitignore` excludes common local secrets and generated outputs.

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

This is a standard Streamlit application. On a Streamlit-compatible host, connect this repository, select `app.py` as the entry point, use Python 3.11 or newer, and install `requirements.txt`. Configure access control and upload limits for the deployment environment. Do not allow public uploads of confidential datasets.

No hosting provider, domain, cloud resource, or paid deployment was provisioned by this repository update. There is no live URL.

## Troubleshooting

- **Missing columns:** include date, commodity, market, and price; check spelling and duplicate headings.
- **Invalid date or price:** use parseable dates and finite positive numeric values; remove currency symbols from price cells.
- **Duplicate observations:** pre-aggregate according to the data source's official methodology.
- **Insufficient history:** provide at least six valid observations; a longer seasonal history is preferable.
- **Multiple units:** select one unit in the dashboard or provide `--unit` in the CLI.
- **Dashboard does not start:** activate the project environment, install `requirements.txt`, and run `python -m streamlit run app.py`.
- **Unexpected forecast:** verify frequency, unit, coverage, and outliers; compare all baselines rather than relying only on Auto.

## Scope and limitations

This repository delivers a validated baseline analysis and forecasting application, not a live market-data feed or a guarantee of future prices. Live Agmarknet connectors, authenticated multi-user access, database persistence, scheduled retraining, model monitoring, and external deployment are not enabled or claimed.
