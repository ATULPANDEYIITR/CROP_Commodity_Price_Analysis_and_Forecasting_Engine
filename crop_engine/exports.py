"""Safe CSV exports for data that may contain user-controlled text."""

from __future__ import annotations

import pandas as pd


_FORMULA_PREFIXES = {"=", "+", "-", "@"}


def _escape_spreadsheet_formula(value: object) -> object:
    """Prefix risky text cells so spreadsheet software treats them as text.

    Numeric values remain numeric. Leading whitespace is considered when
    detecting formulas because spreadsheet applications may ignore it.
    """
    if not isinstance(value, str):
        return value
    if value.startswith(("\t", "\r")) or value.lstrip().startswith(tuple(_FORMULA_PREFIXES)):
        return "'" + value
    return value


def safe_csv_bytes(frame: pd.DataFrame, *, index: bool = False) -> bytes:
    """Serialize a DataFrame as UTF-8 CSV with spreadsheet-formula neutralization.

    The input frame is never modified. This is an export-safety measure, not a
    replacement for validation or contextual output encoding elsewhere.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame.")
    safe_frame = frame.apply(lambda column: column.map(_escape_spreadsheet_formula))
    return safe_frame.to_csv(index=index, lineterminator="\n").encode("utf-8")
