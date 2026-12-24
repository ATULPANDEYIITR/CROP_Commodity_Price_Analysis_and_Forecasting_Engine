# CROP | Commodity Price Analysis and Forecasting Engine

A Python application for validating crop-price observations, exploring market history, comparing transparent time-series baselines, and exporting reproducible forecasts. The included Streamlit dashboard is designed for commodity and mandi-level exploration. A CLI supports repeatable CSV workflows.

> **Data notice:** the built-in dashboard dataset is synthetic demonstration data. It is not sourced from Agmarknet or any live mandi feed. Do not use demo values for procurement, trading, or operational decisions. Upload a verified dataset with documented provenance before interpreting results.

## What it does

- Accepts CSV price observations using canonical fields (`date`, `commodity`, `market`, `price`) and common aliases such as `Arrival_Date`, `Market Name`, and `Modal_Price`.
- Validates dates, labels, finite positive prices, units, and duplicate observation keys. It fails visibly instead of silently correcting ambiguous records.
- Aggregates one selected commodity / market / unit series to daily, weekly, monthly, or quarterly frequency. Empty resample periods are forward-filled from the last known observation to avoid look-ahead leakage.
- Compares seasonal-naive, trend-plus-seasonality, and moving-average baselines using a chronological holdout. Auto mode selects the lowest holdout MAE.
- Reports MAE, RMSE, MAPE, sMAPE, and WAPE; exports forecast values and an indicative residual-based range.
- Provides both an interactive Streamlit dashboard and a command-line CSV workflow.

## Quick start

Python 3.11 or newer is required.

```bash
# Create and activate a virtual environment
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# Install the application and development tools
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

# Launch the dashboard
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. The first view uses a deterministic synthetic sample so the interface works without external data access.

## Input data

Upload a UTF-8 CSV file with these required fields:

| Canonical field | Accepted examples | Meaning |
| --- | --- | --- |
| `date` | `Arrival_Date`, `price_date`, `observation_date` | Observation / arrival date |
| `commodity` | `crop`, `commodity_name` | Crop or commodity label |
| `market` | `Market Name`, `mandi`, `mandi_name` | Market / mandi label |
| `price` | `Modal_Price`, `modalprice`, `average_price`, `price_per_quintal` | Numeric price greater than zero |
| `unit` (optional) | `price_unit`, `measurement_unit` | Unit, e.g. `INR/quintal` |

Example:

```csv
date,commodity,market,price,unit
2024-01-01,Wheat,Lucknow,2250,INR/quintal
2024-02-01,Wheat,Lucknow,2310,INR/quintal
2024-03-01,Wheat,Lucknow,2285,INR/quintal
```

Rules:

- A forecast is calculated for exactly one commodity, market, and unit at a time.
- Duplicate `(date, commodity, market, unit)` observations are rejected. Resolve duplicate records according to the source's published methodology before upload.
- Prices must be finite numeric values greater than zero. The application does not infer or convert units.
- At least six observations are required. Longer histories, particularly multiple seasonal cycles, are preferable.
- The upload limit in the dashboard is 25 MB. Keep raw source files and provenance under your own data-governance controls; the application does not persist uploaded files to a server-side database.

## CLI usage

Run an example forecast using the built-in synthetic dataset:

```bash
python main.py --commodity Wheat --market Lucknow --horizon 6 --frequency MS --model Auto --output forecast.csv
```

Run a forecast on your own CSV:

```bash
python main.py --input path/to/prices.csv --commodity Wheat --market Lucknow --unit INR/quintal --horizon 6 --frequency MS -model Auto --output output/wheat_lucknow.csv
```

The CLI creates the output directory when needed. Available frequencies are `D:, `W-SUN`, `MS`, and `QS`. Available models are `Auto`, `Seasonal naive`, `Trend + seasonality`, and `Moving average`. Use `python main.py --help` for all options.

## Forecasting and evaluation

The engine uses three interpretable baseline approaches:

1. **Seasonal naive:** repeats the latest available seasonal cycle (or the available history when shorter than a cycle).
2. **Trend + seasonality:** least-squares trend with a small Fourier seasonal basis.
3. **Moving average:** carries forward the mean of a recent observation window.

Auto mode reserves the final chronological portion of the aggregated history as a holdout, evaluates each candidate without shuffling, and selects the model with the lowest MAE. The chosen model is refit on all available history for the requested horizon. MAE / RMSE  are expressed in the selected price unit. MAPE, sMAPE, and WAPE are percentages.

The displayed lower / upper band is a simple residual-RMSE-based range from the holdout, not a calibrated probabilistic prediction interval. This version does not claim to account for policy shocks, weather, arrivals, stock levels, transport costs, interventions, or market microstructure. Treat the outputs as baseline decision support and compare them against domain knowledge and stronger models before operational deployment.

## Architecture

```text
app.py / main.py
      |
      v
crop_engine.service
      |
      +--> crop_engine.data        CSV loading, canonicalization, validation
      +--> crop_engine.forecasting resampling, model selection, forecast output
      +--> crop_engine.metrics     chronological holdout metrics
      +--> crop_engine.sample_data deterministic synthetic demo generator
```

The forecasting core is independent of Streamlit. It can be imported from other Python applications:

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

## Configuration

No API key or external service is required. Copy `.env.example` only as a reference for future integrations; the current release does not load secrets or environment-specific credentials. The included `.streamlit/config.toml` caps uploads at 25 MB and disables anonymous usage-stat collection. Additional Streamlit options can be set there when needed. Do not commit credentials or real market datasets unless their licensing and data-governance requirements permit it.

## Testing and quality checks

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m compileall -q crop_engine app.py main.py
```

GitHub Actions runs lint, formatting, tests, and compilation on Python 3.11, 3.12, and 3.13 for pushes and pull requests to `main`.

## Deployment

The app is a standard Streamlit application. For a Streamlit-compatible host:

1. Connect this repository and select `app.py` as the application entry point.
2. Use Python 3.11+ and install `requirements.txt`.
3. Configure an appropriate upload limit and access control for the deployment environment.
4. Use only verified, authorized data sources; do not enable public uploads for confidential datasets.

No hosting provider, domain, cloud resource, or paid deployment was provisioned by this repository update. A public live URL is therefore not available.

## Troubleshooting

- **Missing columns:** ensure the file contains date, commodity, market, and price. Check spelling and duplicate column names.
- **Invalid date / price:** use parseable dates and finite numeric prices greater than zero; remove currency symbols from numeric cells.
- **Duplicate observations:** pre-aggregate duplicates using the source's official methodology and keep the unit consistent.
- **Not enough history:** provide at least six valid observations; one or more complete seasonal cycles are preferable.
- **Multiple units:** select one unit in the dashboard or pass `--unit` in the CLI.
- **Dashboard will not start:** activate the project environment, install `requirements.txt`, and run `python -m streamlit run app.py`.
- **Unexpected forecast:** verify date frequency, unit, source coverage, and outliers. Compare all baseline approaches rather than relying only on Auto.

## Scope and limitations

This repository provides a clean baseline analysis and forecasting application, not a production market-data feed or a guarantee of future prices. Source ingestion connectors, authenticated multi-user access, database persistence, scheduled retraining, model monitoring, and external deployment are intentionally not fabricated or enabled in this release.
