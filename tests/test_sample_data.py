import pandas as pd
import pytest

from crop_engine.sample_data import generate_demo_data


def test_demo_data_is_deterministic_and_labeled_synthetic() -> None:
    first = generate_demo_data(seed=7, periods=12)
    second = generate_demo_data(seed=7, periods=12)
    pd.testing.assert_frame_equal(first, second)
    assert set(first["source"]) == {"synthetic_demo"}
    assert (first["price"] > 0).all()


def test_demo_data_rejects_invalid_period_counts() -> None:
    with pytest.raises(ValueError, match="periods"):
        generate_demo_data(periods=5)
