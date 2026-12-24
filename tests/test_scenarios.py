import numpy as np
import pandas as pd
import pytest

from crop_engine.scenarios import simulate_price_scenarios


def base_forecast() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=4, freq="MS"),
            "forecast": [100.0, 110.0, 120.0, 130.0],
        }
    )


def test_scenario_profiles_apply_expected_non_compounding_shocks() -> None:
    result = simulate_price_scenarios(
        base_forecast(),
        {
            "One time": {"shock_pct": 10, "profile": "one_time"},
            "Persistent": {"shock_pct": 10, "profile": "persistent"},
            "Ramp": {"shock_pct": 12, "profile": "ramp"},
            "Decay": {"shock_pct": 12, "profile": "decay"},
        },
    )
    one_time = result.loc[result["scenario"].eq("One time"), "scenario_forecast"].tolist()
    persistent = result.loc[result["scenario"].eq("Persistent"), "scenario_forecast"].tolist()
    ramp = result.loc[result["scenario"].eq("Ramp"), "applied_shock_pct"].tolist()
    decay = result.loc[result["scenario"].eq("Decay"), "applied_shock_pct"].tolist()
    np.testing.assert_allclose(one_time, [110.0, 110.0, 120.0, 130.0])
    np.testing.assert_allclose(persistent, [110.0, 121.0, 132.0, 143.0])
    np.testing.assert_allclose(ramp, [0.0, 4.0, 8.0, 12.0])
    np.testing.assert_allclose(decay, [12.0, 8.0, 4.0, 0.0])
    assert len(result.loc[result["scenario"].eq("Baseline")]) == 4


def test_scenario_output_preserves_baseline_and_has_auditable_deltas() -> None:
    baseline = base_forecast()
    result = simulate_price_scenarios(
        baseline, {"Downside": {"shock_pct": -20, "profile": "persistent"}}
    )
    scenario = result.loc[result["scenario"].eq("Downside")]
    assert scenario["baseline_forecast"].tolist() == baseline["forecast"].tolist()
    assert scenario["scenario_forecast"].tolist() == [80.0, 88.0, 96.0, 104.0]
    assert scenario["absolute_change"].tolist() == [-20.0, -22.0, -24.0, -26.0]


@pytest.mark.parametrize(
    "configuration",
    [
        {"shock_pct": -95, "profile": "persistent"},
        {"shock_pct": 301, "profile": "persistent"},
        {"shock_pct": True, "profile": "persistent"},
        {"shock_pct": 10, "profile": "unknown"},
    ],
)
def test_scenarios_reject_invalid_shocks_and_profiles(configuration: dict) -> None:
    with pytest.raises(ValueError):
        simulate_price_scenarios(base_forecast(), {"Invalid": configuration})


def test_scenarios_reject_invalid_forecast_schema_values_and_dates() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        simulate_price_scenarios(pd.DataFrame({"date": []}), {})
    invalid = base_forecast()
    invalid.loc[0, "forecast"] = -1
    with pytest.raises(ValueError, match="non-negative"):
        simulate_price_scenarios(invalid, {})
    unsorted = base_forecast().iloc[::-1]
    with pytest.raises(ValueError, match="ascending"):
        simulate_price_scenarios(unsorted, {})


def test_scenario_names_and_empty_forecast_are_validated() -> None:
    with pytest.raises(ValueError, match="Baseline"):
        simulate_price_scenarios(
            base_forecast(),
            {"baseline": {"shock_pct": 1, "profile": "persistent"}},
        )
    with pytest.raises(ValueError, match="at least one"):
        simulate_price_scenarios(base_forecast().head(0), {})
