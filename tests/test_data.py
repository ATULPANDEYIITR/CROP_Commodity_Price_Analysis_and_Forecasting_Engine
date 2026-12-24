import pandas as pd
import pytest

from crop_engine.data import (
    DataValidationError,
    normalize_price_data,
    read_price_csv,
)


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Arrival_Date": ["2024-02-01", "2024-01-01"],
            "Commodity Name": ["Wheat", "Wheat"],
            "Market Name": ["Lucknow", "Lucknow"],
            "Modal Price": [2500, 2400],
            "Price Unit": ["INR/quintal", "INR/quintal"],
        }
    )


def test_normalizes_common_agmarknet_columns_and_sorts_dates() -> None:
    result = normalize_price_data(sample_frame())
    assert list(result.columns[:5]) == ["date", "commodity", "market", "price", "unit"]
    assert result.iloc[0]["date"] == pd.Timestamp("2024-01-01")
    assert result.iloc[0]["price"] == 2400


def test_rejects_missing_required_columns() -> None:
    with pytest.raises(DataValidationError, match="Missing required"):
        normalize_price_data(pd.DataFrame({"crop": ["Wheat"]}))


@pytest.mark.parametrize("value", ["not-a-date", None, ""])
def test_rejects_invalid_dates(value: object) -> None:
    frame = sample_frame()
    frame.loc[0, "Arrival_Date"] = value
    with pytest.raises(DataValidationError, match="Invalid date"):
        normalize_price_data(frame)


@pytest.mark.parametrize("value", [0, -10, "unknown", float("inf"), float("nan")])
def test_rejects_non_positive_or_non_finite_prices(value: object) -> None:
    frame = sample_frame().astype({"Modal Price": "object"})
    frame.loc[0, "Modal Price"] = value
    with pytest.raises(DataValidationError, match="finite numeric"):
        normalize_price_data(frame)


def test_rejects_duplicate_observation_keys() -> None:
    frame = sample_frame()
    frame.loc[1, "Arrival_Date"] = frame.loc[0, "Arrival_Date"]
    with pytest.raises(DataValidationError, match="Duplicate"):
        normalize_price_data(frame)


def test_rejects_blank_labels() -> None:
    frame = sample_frame()
    frame.loc[0, "Market Name"] = "  "
    with pytest.raises(DataValidationError, match="blank"):
        normalize_price_data(frame)


def test_csv_reader_accepts_file_like_input() -> None:
    from io import StringIO

    source = StringIO("date,commodity,market,price\n2024-01-01,Wheat,Lucknow,2200\n")
    result = read_price_csv(source)
    assert len(result) == 1
    assert result.loc[0, "unit"] == "unspecified"


def test_rejects_ambiguous_price_aliases() -> None:
    frame = sample_frame().rename(columns={"Modal Price": "modal_price"})
    frame["price"] = [2500, 2400]
    with pytest.raises(DataValidationError, match="Ambiguous column mapping"):
        normalize_price_data(frame)
