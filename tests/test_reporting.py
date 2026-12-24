import json

import pandas as pd

from crop_engine.reporting import (
    build_forecast_audit_report,
    write_forecast_audit_report,
)
from crop_engine.sample_data import generate_demo_data
from crop_engine.service import run_forecast


def build_report(data: pd.DataFrame) -> dict:
    result = run_forecast(
        data,
        commodity="Wheat",
        market="Lucknow",
        unit="INR/quintal",
        horizon=3,
        interval_coverage=0.9,
    )
    return build_forecast_audit_report(
        data,
        result,
        commodity="Wheat",
        market="Lucknow",
        unit="INR/quintal",
        requested_model="Auto",
    )


def test_audit_report_contains_fingerprints_metrics_and_forecast() -> None:
    report = build_report(generate_demo_data())
    assert report["schema_version"] == "1.0"
    assert len(report["run_id"]) == 24
    assert len(report["dataset"]["sha256"]) == 64
    assert report["dataset"]["is_synthetic"] is True
    assert report["configuration"]["interval_coverage"] == 0.9
    assert report["evaluation"]["rolling_folds"] >= 2
    assert len(report["forecast"]) == 3
    assert "source rows" in report["privacy_note"]


def test_run_id_is_stable_and_dataset_hash_changes_with_input() -> None:
    data = generate_demo_data()
    first = build_report(data)
    second = build_report(data.copy())
    assert first["run_id"] == second["run_id"]
    changed = data.copy()
    changed.loc[0, "price"] = float(changed.loc[0, "price"]) + 1
    third = build_report(changed)
    assert first["dataset"]["sha256"] != third["dataset"]["sha256"]
    assert first["run_id"] != third["run_id"]


def test_audit_report_writes_valid_json_and_creates_directories(tmp_path) -> None:
    report = build_report(generate_demo_data())
    destination = write_forecast_audit_report(
        tmp_path / "nested" / "reports" / "forecast.json", report
    )
    assert destination.exists()
    saved = json.loads(destination.read_text(encoding="utf-8"))
    assert saved["run_id"] == report["run_id"]
    assert not destination.with_name(destination.name + ".tmp").exists()
