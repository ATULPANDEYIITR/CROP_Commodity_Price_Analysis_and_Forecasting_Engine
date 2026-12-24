import subprocess
import sys
from pathlib import Path


def test_cli_writes_forecast_csv(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "forecast.csv"
    completed = subprocess.run(
        [
            sys.executable,
            "main.py",
            "--commodity",
            "Wheat",
            "--market",
            "Lucknow",
            "--horizon",
            "3",
            "--output",
            str(output),
            "--report-json",
            str(tmp_path / "nested" / "audit.json"),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert output.exists()
    assert len(output.read_text(encoding="utf-8").splitlines()) == 4
    assert "Model:" in completed.stdout
    audit = tmp_path / "nested" / "audit.json"
    assert audit.exists()
    report = json.loads(audit.read_text(encoding="utf-8"))
    assert len(report["dataset"]["sha256"]) == 64


def test_cli_help_is_available() -> None:
    completed = subprocess.run(
        [sys.executable, "main.py", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "--input" in completed.stdout
    assert "--interval-coverage" in completed.stdout
    assert "Holt damped trend" in completed.stdout
