"""Machine-readable provenance and audit reports for forecast runs."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from crop_engine.data import normalize_price_data
from crop_engine.forecasting import ForecastResult


def _frame_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to JSON-safe records, including null for missing metrics."""
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def _finite_metrics(metrics: dict[str, float]) -> dict[str, float | None]:
    result: dict[str, float | None] = {}
    for name, value in metrics.items():
        numeric = float(value)
        result[name] = numeric if pd.notna(numeric) and abs(numeric) != float("inf") else None
    return result


def build_forecast_audit_report(
    data: pd.DataFrame,
    result: ForecastResult,
    commodity: str,
    market: str,
    unit: str,
    requested_model: str,
) -> dict[str, Any]:
    """Build a privacy-conscious JSON report with a stable input and run fingerprint."""
    clean = normalize_price_data(data)
    canonical = clean.copy()
    canonical["date"] = canonical["date"].dt.strftime("%Y-%m-%d")
    canonical_csv = canonical.to_csv(index=False, lineterminator="\n", float_format="%.12g")
    dataset_hash = hashlib.sha256(canonical_csv.encode("utf-8")).hexdigest()

    configuration = {
        "commodity": commodity,
        "market": market,
        "unit": unit,
        "frequency": result.frequency,
        "horizon": int(len(result.forecast)),
        "requested_model": requested_model,
        "selected_model": result.selected_model,
        "interval_coverage": float(result.interval_coverage),
    }
    run_payload = json.dumps(
        {"dataset_sha256": dataset_hash, "configuration": configuration},
        sort_keys=True,
        separators=(",", ":"),
    )
    run_id = hashlib.sha256(run_payload.encode("utf-8")).hexdigest()[:24]

    source_values = (
        clean["source"].dropna().astype(str).unique().tolist()
        if "source" in clean.columns
        else []
    )
    is_synthetic = bool(source_values) and all(
        value == "synthetic_demo" for value in source_values
    )
    return {
        "schema_version": "1.0",
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "sha256": dataset_hash,
            "row_count": int(len(clean)),
            "commodity_count": int(clean["commodity"].nunique()),
            "market_count": int(clean["market"].nunique()),
            "units": sorted(clean["unit"].astype(str).unique().tolist()),
            "start_date": clean["date"].min().strftime("%Y-%m-%d"),
            "end_date": clean["date"].max().strftime("%Y-%m-%d"),
            "source_labels": source_values,
            "is_synthetic": is_synthetic,
        },
        "configuration": configuration,
        "evaluation": {
            "holdout_metrics": _finite_metrics(result.metrics),
            "rolling_origin_backtest": _frame_records(result.backtest),
            "comparison": _frame_records(result.comparison),
            "validation_observations": _frame_records(result.validation),
            "rolling_folds": (
                int(result.backtest["folds"].max()) if not result.backtest.empty else 0
            ),
            "interval_radius": float(result.interval_radius),
            "interval_interpretation": (
                "Finite-sample rank of absolute final-holdout residuals. "
                "Not guaranteed under serial dependence or structural market changes."
            ),
        },
        "forecast": _frame_records(result.forecast),
        "warnings": list(result.warnings),
        "privacy_note": (
            "This report contains summary metadata and forecast outputs only. "
            "It does not embed source rows or uploaded file contents."
        ),
    }


def write_forecast_audit_report(
    path: str | Path,
    report: dict[str, Any],
) -> Path:
    """Write an audit report atomically, creating parent directories as needed."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(payload, encoding="utf-8")
    temporary.replace(destination)
    return destination
