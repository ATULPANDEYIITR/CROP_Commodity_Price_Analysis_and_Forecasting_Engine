"""Command-line entry point for repeatable CSV-to-forecast workflows."""

from __future__ import annotations

import argparse
from pathlib import Path

from crop_engine.data import DataValidationError, read_price_csv
from crop_engine.forecasting import MODEL_NAMES
from crop_engine.sample_data import generate_demo_data
from crop_engine.service import run_forecast


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate commodity prices and create a transparent baseline forecast."
    )
    parser.add_argument("--input", type=Path, help="Input CSV. Demo data is used when omitted.")
    parser.add_argument("--commodity", default="Wheat", help="Commodity/crop name.")
    parser.add_argument("--market", default="Lucknow", help="Market/mandi name.")
    parser.add_argument("--unit", help="Price unit (required when a series has multiple units).")
    parser.add_argument("--horizon", type=int, default=6, help="Forecast periods (1-36).")
    parser.add_argument(
        "--frequency",
        choices=("D", "W-SUN", "MS", "QS"),
        default="MS",
        help="Aggregation frequency.",
    )
    parser.add_argument("--model", choices=MODEL_NAMES, default="Auto", help="Forecast model.")
    parser.add_argument(
        "--output", type=Path, default=Path("forecast.csv"), help="Forecast CSV path."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        data = read_price_csv(args.input) if args.input else generate_demo_data()
        result = run_forecast(
            data,
            commodity=args.commodity,
            market=args.market,
            unit=args.unit,
            horizon=args.horizon,
            frequency=args.frequency,
            model=args.model,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        result.forecast.to_csv(args.output, index=False)
    except (DataValidationError, OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"Commodity: {args.commodity} | Market: {args.market}")
    print(f"Model: {result.selected_model} | Observations: {result.observations}")
    print(f"Holdout MAE: {result.metrics['mae']:.2f} | RMSE: {result.metrics['rmse']:.2f}")
    print(f"Forecast written to: {args.output.resolve()}")
    return 0
