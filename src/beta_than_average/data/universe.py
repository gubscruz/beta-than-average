"""Create a dated, auditable snapshot of the current S&P 500 universe."""

from __future__ import annotations

import io
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from beta_than_average.data.snapshots import sha256_bytes, write_csv_snapshot

SP500_SOURCE_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


class UniverseSourceError(RuntimeError):
    """Raised when the external membership table is missing or malformed."""


def snapshot_sp500_universe(
    output: Path,
    *,
    as_of: date | None = None,
    source_url: str = SP500_SOURCE_URL,
    overwrite: bool = False,
) -> tuple[Path, Path]:
    """Fetch and snapshot current constituents with Yahoo-compatible symbols."""

    request = urllib.request.Request(
        source_url,
        headers={"User-Agent": "beta-than-average research/0.1 (universe snapshot)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        source_payload = response.read()

    constituents = parse_sp500_html(source_payload)
    retrieved_at = datetime.now(UTC)
    effective_date = as_of or retrieved_at.date()
    constituents.insert(0, "snapshot_date", effective_date.isoformat())

    manifest = {
        "dataset": "current_sp500_constituents",
        "snapshot_date": effective_date.isoformat(),
        "source_url": source_url,
        "source_retrieved_at": retrieved_at.isoformat(),
        "source_sha256": sha256_bytes(source_payload),
        "row_count": len(constituents),
        "known_limitation": "Static current membership creates survivorship bias.",
    }
    return write_csv_snapshot(
        constituents,
        output,
        manifest,
        compress=False,
        overwrite=overwrite,
    )


def parse_sp500_html(payload: bytes) -> pd.DataFrame:
    tables = pd.read_html(io.BytesIO(payload), match="Symbol")
    candidates = [table for table in tables if {"Symbol", "Security"}.issubset(table.columns)]
    if len(candidates) != 1:
        raise UniverseSourceError(
            f"Expected one constituent table with Symbol and Security; found {len(candidates)}."
        )

    table = candidates[0].copy()
    selected_columns = {
        "Symbol": "source_symbol",
        "Security": "security",
        "GICS Sector": "gics_sector",
        "GICS Sub-Industry": "gics_sub_industry",
        "Date added": "date_added",
        "CIK": "cik",
    }
    missing = set(selected_columns).difference(table.columns)
    if missing:
        raise UniverseSourceError(f"Missing universe columns: {', '.join(sorted(missing))}.")

    normalized = table[list(selected_columns)].rename(columns=selected_columns)
    normalized["source_symbol"] = normalized["source_symbol"].astype(str).str.strip()
    normalized["symbol"] = normalized["source_symbol"].str.replace(".", "-", regex=False)
    normalized["cik"] = normalized["cik"].astype(str).str.zfill(10)

    if normalized["symbol"].duplicated().any() or normalized["symbol"].eq("").any():
        raise UniverseSourceError("Universe contains blank or duplicate normalized symbols.")

    ordered = [
        "symbol",
        "source_symbol",
        "security",
        "gics_sector",
        "gics_sub_industry",
        "date_added",
        "cik",
    ]
    return normalized[ordered].sort_values("symbol", kind="stable").reset_index(drop=True)
