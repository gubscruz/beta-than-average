from pathlib import Path

import pandas as pd

from beta_than_average.data.quality import assess_price_file, assess_price_quality


def _prices() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": ["A", "A", "B"],
            "session_date": ["2024-01-02", "2024-01-03", "2024-01-02"],
            "open": [10.0, 10.5, 20.0],
            "high": [11.0, 11.0, 21.0],
            "low": [9.0, 10.0, 19.0],
            "close": [10.5, 10.8, 20.5],
            "adj_close": [10.5, 10.8, 20.5],
            "volume": [1000, 1200, 900],
        }
    )


def test_quality_report_separates_eligibility_warning_from_failure() -> None:
    report = assess_price_quality(_prices(), minimum_sessions=2)

    assert report["status"] == "pass_with_warnings"
    assert report["hard_failure_count"] == 0
    assert report["eligible_symbol_count"] == 1
    assert report["symbols_below_minimum_history"] == {"B": 1}


def test_invalid_prices_are_hard_failures() -> None:
    frame = _prices()
    frame.loc[0, "close"] = 0

    report = assess_price_quality(frame, minimum_sessions=1)

    assert report["status"] == "fail"
    assert report["nonpositive_price_row_count"] == 1


def test_price_file_report_is_tied_to_input_hash(tmp_path: Path) -> None:
    input_path = tmp_path / "prices.csv"
    output_path = tmp_path / "quality.json"
    _prices().to_csv(input_path, index=False)

    report = assess_price_file(input_path, output_path, minimum_sessions=1)

    assert output_path.exists()
    assert len(report["input_file_sha256"]) == 64
