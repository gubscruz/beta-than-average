"""Deterministic quality diagnostics for normalized daily price panels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from beta_than_average.data.snapshots import SnapshotExistsError, sha256_file

_PRICE_COLUMNS = ("open", "high", "low", "close", "adj_close")
_REQUIRED_COLUMNS = ("symbol", "session_date", *_PRICE_COLUMNS, "volume")


def assess_price_quality(frame: pd.DataFrame, *, minimum_sessions: int = 252) -> dict[str, Any]:
    """Return hard failures, warnings and eligibility coverage without mutating data."""

    if minimum_sessions <= 0:
        raise ValueError("minimum_sessions must be positive.")
    missing_columns = sorted(set(_REQUIRED_COLUMNS).difference(frame.columns))
    if missing_columns:
        raise ValueError(f"Missing price columns: {', '.join(missing_columns)}.")

    duplicate_count = int(frame.duplicated(["symbol", "session_date"]).sum())
    missing_values = {column: int(frame[column].isna().sum()) for column in _REQUIRED_COLUMNS}
    nonpositive_price_rows = int((frame[list(_PRICE_COLUMNS)] <= 0).any(axis=1).sum())
    negative_volume_rows = int((frame["volume"] < 0).sum())

    row_max = frame[["open", "close", "low"]].max(axis=1)
    row_min = frame[["open", "close", "high"]].min(axis=1)
    invalid_ohlc = (frame["high"] < row_max) | (frame["low"] > row_min)
    invalid_examples = frame.loc[
        invalid_ohlc, ["symbol", "session_date", *_PRICE_COLUMNS]
    ].head(20)

    counts = frame.groupby("symbol", observed=True).size().sort_values()
    below_minimum = counts[counts < minimum_sessions]
    last_sessions = frame.groupby("symbol", observed=True)["session_date"].max()
    global_last_session = str(frame["session_date"].max())
    stale_symbols = sorted(last_sessions[last_sessions < global_last_session].index.astype(str))

    hard_failure_count = (
        duplicate_count
        + sum(missing_values.values())
        + nonpositive_price_rows
        + negative_volume_rows
    )
    warning_count = int(invalid_ohlc.sum()) + len(below_minimum) + len(stale_symbols)
    status = "fail" if hard_failure_count else "pass_with_warnings" if warning_count else "pass"

    return {
        "status": status,
        "row_count": len(frame),
        "symbol_count": int(frame["symbol"].nunique()),
        "first_session": str(frame["session_date"].min()),
        "last_session": global_last_session,
        "duplicate_key_count": duplicate_count,
        "missing_values": missing_values,
        "nonpositive_price_row_count": nonpositive_price_rows,
        "negative_volume_row_count": negative_volume_rows,
        "invalid_ohlc_row_count": int(invalid_ohlc.sum()),
        "invalid_ohlc_examples": invalid_examples.to_dict("records"),
        "minimum_sessions": minimum_sessions,
        "eligible_symbol_count": int((counts >= minimum_sessions).sum()),
        "symbols_below_minimum_history": {
            str(symbol): int(count) for symbol, count in below_minimum.items()
        },
        "symbols_ending_before_last_session": stale_symbols,
        "hard_failure_count": hard_failure_count,
        "warning_count": warning_count,
    }


def assess_price_file(
    input_path: Path,
    output_path: Path,
    *,
    minimum_sessions: int = 252,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Assess a local snapshot and persist a report tied to its compressed-file hash."""

    if output_path.exists() and not overwrite:
        raise SnapshotExistsError(f"Quality report already exists: {output_path}.")
    frame = pd.read_csv(input_path)
    report = assess_price_quality(frame, minimum_sessions=minimum_sessions)
    report["input_path"] = str(input_path)
    report["input_file_sha256"] = sha256_file(input_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.parent / f".{output_path.name}.tmp"
    try:
        temporary_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(output_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return report
