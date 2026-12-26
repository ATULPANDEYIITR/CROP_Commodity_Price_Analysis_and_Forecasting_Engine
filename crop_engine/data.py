"""Input loading, schema normalization, and validation for price observations."""

from __future__ import annotations

import re
from pathlib import Path
from typing import IO, Any

import numpy as np
import pandas as pd


class DataValidationError(ValueError):
    """Raised when a price dataset cannot be safely used for analysis."""

    def __init__(self, messages: str | list[str]) -> None:
        self.messages = [messages] if isinstance(messages, str) else messages
        super().__init__("; ".join(self.messages))


_COLUMN_ALIASES = {
    "date": ("date", "arrival_date", "price_date", "observation_date"),
    "commodity": ("commodity", "crop", "commodity_name", "crop_name"),
    "market": ("market", "market_name", "mandi", "mandi_name"),
    "price": (
        "price",
        "modal_price",
        "modalprice",
        "average_price",
        "avg_price",
        "price_per_quintal",
    ),
    "unit": ("unit", "price_unit", "measurement_unit"),
}
_REQUIRED_COLUMNS = ("date", "commodity", "market", "price")


def _normalise_column_name(value: Any) -> str:
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def normalize_price_data(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a canonical, validated copy of a commodity-price dataset.

    Required columns are date, commodity, market, and price. Common Agmarknet
    column names (including ``Arrival_Date`` and ``Modal_Price``) are accepted.
    Duplicate observations are rejected rather than silently averaged.
    """
    if not isinstance(frame, pd.DataFrame):
        raise DataValidationError("Input must be a pandas DataFrame.")
    if frame.empty:
        raise DataValidationError("The dataset is empty.")

    data = frame.copy()
    normalized_names = [_normalise_column_name(column) for column in data.columns]
    if len(set(normalized_names)) != len(normalized_names):
        raise DataValidationError("Column names are ambiguous after normalization.")
    data.columns = normalized_names

    rename_map: dict[str, str] = {}
    for canonical, aliases in _COLUMN_ALIASES.items():
        matches = [alias for alias in aliases if alias in data.columns]
        if len(matches) > 1:
            raise DataValidationError(
                f"Ambiguous column mapping for '{canonical}': {', '.join(matches)}. "
                "Keep one source column for each canonical field."
            )
        if matches:
            rename_map[matches[0]] = canonical
    data = data.rename(columns=rename_map)

    missing = [column for column in _REQUIRED_COLUMNS if column not in data.columns]
    if missing:
        raise DataValidationError(
            f"Missing required column(s): {', '.join(missing)}. "
            "Required fields are date, commodity, market, and price."
        )

    parsed_dates = pd.to_datetime(data["date"], errors="coerce", utc=True, format="mixed")
    invalid_dates = parsed_dates.isna()
    if invalid_dates.any():
        examples = data.loc[invalid_dates, "date"].astype(str).head(3).tolist()
        raise DataValidationError(f"Invalid date value(s): {', '.join(examples)}.")
    data["date"] = parsed_dates.dt.tz_convert(None).dt.normalize()

    for column in ("commodity", "market"):
        data[column] = data[column].astype("string").str.strip()
        invalid_labels = data[column].isna() | data[column].eq("")
        if invalid_labels.any():
            raise DataValidationError(f"Column '{column}' contains blank values.")

    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    numeric_prices = data["price"].to_numpy(dtype=float)
    invalid_prices = ~np.isfinite(numeric_prices) | (numeric_prices <= 0)
    if invalid_prices.any():
        raise DataValidationError("Price values must be finite numeric values greater than zero.")

    if "unit" not in data.columns:
        data["unit"] = "unspecified"
    data["unit"] = data["unit"].astype("string").str.strip()
    data.loc[data["unit"].isna() | data["unit"].eq(""), "unit"] = "unspecified"

    key_columns = ["date", "commodity", "market", "unit"]
    duplicates = data.duplicated(subset=key_columns, keep=False)
    if duplicates.any():
        examples = data.loc[duplicates, key_columns].head(3).to_dict("records")
        raise DataValidationError(
            "Duplicate date/commodity/market/unit observations found. "
            f"Resolve duplicates before forecasting. Examples: {examples}"
        )

    return data.sort_values(key_columns, kind="stable").reset_index(drop=True)


def _source_size_bytes(source: str | Path | IO[str] | IO[bytes]) -> int | None:
    """Return a source's byte size when it can be determined without consuming it."""
    if isinstance(source, (str, Path)):
        try:
            return Path(source).stat().st_size
        except OSError:
            return None

    declared_size = getattr(source, "size", None)
    if isinstance(declared_size, int) and not isinstance(declared_size, bool):
        return declared_size

    try:
        if source.seekable():
            position = source.tell()
            source.seek(0, 2)
            size = source.tell()
            source.seek(position)
            return int(size)
    except (AttributeError, OSError, ValueError):
        return None
    return None


def read_price_csv(
    source: str | Path | IO[str] | IO[bytes],
    *,
    max_bytes: int | None = None,
) -> pd.DataFrame:
    """Read a CSV file or file-like object and validate its price records.

    max_bytes is optional so command-line and library callers retain their
    existing behaviour. Interactive upload surfaces should set an explicit limit.
    File-like source positions are preserved while their size is inspected.
    """
    if max_bytes is not None:
        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer.")
        source_size = _source_size_bytes(source)
        if source_size is not None and source_size > max_bytes:
            raise DataValidationError(
                f"CSV input is {source_size:,} bytes and exceeds the configured "
                f"{max_bytes:,}-byte limit."
            )
    try:
        raw = pd.read_csv(source)
    except (OSError, UnicodeError, pd.errors.ParserError, ValueError) as exc:
        raise DataValidationError(f"Could not read CSV input: {exc}") from exc
    return normalize_price_data(raw)
