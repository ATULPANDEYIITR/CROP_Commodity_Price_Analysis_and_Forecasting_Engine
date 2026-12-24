import math

import pytest

from crop_engine.metrics import evaluate_forecast


def test_metrics_for_known_values() -> None:
    result = evaluate_forecast([100, 200], [110, 180])
    assert result["mae"] == 15
    assert result["rmse"] == pytest.approx(math.sqrt(250))
    assert result["wape"] == 10
    assert result["mape"] == 10


def test_metrics_reject_empty_or_mismatched_inputs() -> None:
    with pytest.raises(ValueError, match="same non-zero length"):
        evaluate_forecast([], [])
    with pytest.raises(ValueError, match="same non-zero length"):
        evaluate_forecast([1, 2], [1])


def test_metrics_reject_non_finite_values() -> None:
    with pytest.raises(ValueError, match="finite"):
        evaluate_forecast([1, float("nan")], [1, 2])


def test_zero_actuals_do_not_divide_by_zero() -> None:
    result = evaluate_forecast([0, 0], [0, 1])
    assert math.isnan(result["mape"])
    assert result["smape"] == 200
    assert math.isnan(result["wape"])
