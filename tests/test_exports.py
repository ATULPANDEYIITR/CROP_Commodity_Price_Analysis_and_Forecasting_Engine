import io

import pandas as pd
import pytest

from crop_engine.exports import safe_csv_bytes


def test_safe_csv_export_neutralizes_formula_like_text() -> None:
    frame = pd.DataFrame(
        {
            "market": ["=HYPERLINK('https://example.invalid')", " +SUM(1,1)", "\t@cmd"],
            "price": [1200.5, -20.0, 0.0],
            "note": ["ordinary text", None, "-a text label"],
        }
    )
    original = frame.copy(deep=True)

    exported = safe_csv_bytes(frame).decode("utf-8")
    parsed = pd.read_csv(io.StringIO(exported))

    assert parsed.loc[0, "market"].startswith("'=")
    assert parsed.loc[1, "market"].startswith("' ")
    assert parsed.loc[2, "market"].startswith("'\t")
    assert parsed["price"].tolist() == [1200.5, -20.0, 0.0]
    assert parsed.loc[2, "note"] == "'-a text label"
    pd.testing.assert_frame_equal(frame, original)


def test_safe_csv_export_rejects_non_dataframe_input() -> None:
    with pytest.raises(TypeError, match="pandas DataFrame"):
        safe_csv_bytes([{"market": "Lucknow"}])  # type: ignore[arg-type]
