"""Command-line entry point for repeatable CSV-to-forecast workflows."""

from __future__ import annotations

import argparse
from pathlib import Path

from crop_engine.data import DataValidationError, read_price_csv
from crop_engine.forecasting import MODEL_NAMES
from crop_engine.reporting import build_forecast_audit_report, write_forecast_audit_report
from crop_engine.sample_data import generate_demo_data
from crop_engine.scenarios import SCENARIO_PROFILES, simulate_price_scenarios
from crop_engine.service import run_forecast


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate commodity prices and create an advanced baseline forecast."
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
        "--interval-coverage",
        type=float,
        choices=(0.8, 0.9, 0.95),
        default=0.8,
        help="Empirical absolute-residual band coverage (0.8, 0.9, or 0.95).",
    )
    parser.add_argument(
        "--output", type=Path, default=Path("forecast.csv"), help="Forecast CSV path."
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        help="Optional privacy-conscious JSON audit report path.",
    )
    parser.add_argument(
        "--scenario-pct",
        type=float,
        help="Optional price shock percentage (-90 to 300); requires --scenario-output.",
    )
    parser.add_argument(
        "--scenario-profile",
        choices=SCENARIO_PROFILES,
        default="persistent",
        help="Shock timing profile: one_time, persistent, ramp, or decay.",
    )
    parser.add_argument(
        "--scenario-output",
        type=Path,
        help="Optional CSV path for baseline and user-defined scenario paths.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.scenario_pct is None) != (args.scenario_output is None):
        parser.error("--scenario-pct and --scenario-output must be provided together.")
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
            interval_coverage=args.interval_coverage,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        result.forecast.to_csv(args.output, index=False)
        if args.report_json:
            report = build_forecast_audit_report(
                data,
                result,
                commodity=args.commodity,
                market=args.market,
                unit=args.unit
                or str(
                    data.loc[
                        data["commodity"].eq(args.commodity)
                        & data["market"].eq(args.market),
                        "unit",
                    ].iloc[0]
                ),
                requested_model=args.model,
            )
            write_forecast_audit_report(args.report_json, report)
        if args.scenario_output:
            scenario = simulate_price_scenarios(
                result.forecast,
                {
                    "User-defined scenario": {
                        "shock_pct": args.scenario_pct,
                        "profile": args.scenario_profile,
                    }
                },
            )
            args.scenario_output.parent.mkdir(parents=True, exist_ok=True)
            scenario.to_csv(args.scenario_output, index=False)
    except (DataValidationError, OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"Commodity: {args.commodity} | Market: {args.market}")
    print(f"Model: {result.selected_model} | Observations: {result.observations}")
    print(f"Holdout MAE: {result.metrics['mae']:.2f} | RMSE: {result.metrics['rmse']:.2f}")
    if not result.backtest.empty:
        chosen = result.backtest.loc[
            result.backtest["model"].eq(result.selected_model)
        ].iloc[0]
        print(
            f"Rolling-origin MAE: {chosen['rolling_mae']:.2f} "
            f"| Folds: {int(chosen['folds'])} x {int(chosen['horizon'])}"
        )
    print(
        f"Empirical residual band: {result.interval_coverage:.0%} "
        f"| Radius: {result.interval_radius:.2f}"
    )
    print(f"Forecast written to: {args.output.resolve()}")
    if args.report_json:
        print(f"Audit report written to: {args.report_json.resolve()}")
    if args.scenario_output:
        print(f"Scenario paths written to: {args.scenario_output.resolve()}")
    for warning in result.warnings:
        print(f"WARNING: {warning}")
    return 0
