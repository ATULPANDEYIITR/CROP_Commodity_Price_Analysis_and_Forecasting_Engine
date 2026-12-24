"""Transparent what-if price-shock scenarios applied to an existing forecast."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

SCENARIO_PROFILES = ("one_time", "persistent", "ramp", "decay")


def _shock_path(shock_pct: float, profile: str, periods: int) -> np.ndarray:
    if profile == "one_time":
        path = np.zeros(periods, dtype=float)
        path[0] = shock_pct
        return path
    if profile == "persistent":
        return np.full(periods, shock_pct, dtype=float)
    if profile == "ramp":
        return np.linspace(0.0, shock_pct, periods, dtype=float)
    if profile == "decay":
        return np.linspace(shock_pct, 0.0, periods, dtype=float)
    raise ValueError(f"profile must be one of: {', '.join(SCENARIO_PROFILES)}.")


def simulate_price_scenarios(
    forecast: pd.DataFrame,
    scenarios: Mapping[str, Mapping[str, float | str]],
) -> pd.DataFrame:
    """Apply non-compounding percentage shocks to a baseline forecast path.

    Each scenario must supply shock_pct and a profile: one_time applies only to
    the first forecast period, persistent applies to every period, ramp grows
    linearly from zero, and decay fades linearly to zero. The baseline is always
    included. This is a deterministic sensitivity tool, not an economic elasticity
    model or a probability distribution.
    """
    required = {"date", "forecast"}
    missing = required.difference(forecast.columns)
    if missing:
        raise ValueError(f"forecast is missing columns: {', '.join(sorted(missing))}.")
    if forecast.empty:
        raise ValueError("forecast must contain at least one period.")
    if forecast["date"].isna().any():
        raise ValueError("forecast dates must be present and unique.")
    dates = pd.to_datetime(forecast["date"], errors="coerce")
    if (
        dates.isna().any()
        or dates.duplicated().any()
        or not dates.is_monotonic_increasing
    ):
        raise ValueError("forecast dates must be valid and in ascending order.")
    baseline = pd.to_numeric(forecast["forecast"], errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(baseline).all() or (baseline < 0).any():
        raise ValueError("forecast values must be finite and non-negative.")
    if not isinstance(scenarios, Mapping):
        raise ValueError("scenarios must be a mapping of scenario names to configurations.")

    definitions: list[tuple[str, float, str]] = [("Baseline", 0.0, "persistent")]
    for name, configuration in scenarios.items():
        if not isinstance(name, str) or not name.strip() or name.strip().casefold() == "baseline":
            raise ValueError("scenario names must be nonblank and cannot be 'Baseline'.")
        if not isinstance(configuration, Mapping):
            raise ValueError(f"Scenario '{name}' must have a mapping configuration.")
        shock = configuration.get("shock_pct")
        profile = configuration.get("profile")
        if (
            not isinstance(shock, (int, float))
            or isinstance(shock, bool)
            or not np.isfinite(float(shock))
            or not -90.0 <= float(shock) <= 300.0
        ):
            raise ValueError(f"Scenario '{name}' shock_pct must be between -90 and 300.")
        if profile not in SCENARIO_PROFILES:
            raise ValueError(
                f"Scenario '{name}' profile must be one of: {', '.join(SCENARIO_PROFILES)}."
            )
        definitions.append((name.strip(), float(shock), str(profile)))

    frames: list[pd.DataFrame] = []
    for name, shock, profile in definitions:
        applied = _shock_path(shock, profile, len(baseline))
        scenario_values = baseline * (1.0 + applied / 100.0)
        frames.append(
            pd.DataFrame(
                {
                    "date": dates.to_numpy(),
                    "scenario": name,
                    "profile": profile if name != "Baseline" else "baseline",
                    "baseline_forecast": baseline,
                    "applied_shock_pct": applied,
                    "scenario_forecast": scenario_values,
                    "absolute_change": scenario_values - baseline,
                    "change_pct": applied,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
