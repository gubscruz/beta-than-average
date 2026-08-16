"""Auditable daily price-volume snapshots fetched through yfinance."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import yfinance as yf

from beta_than_average.data.snapshots import write_csv_snapshot

_CORE_PRICE_COLUMNS = ("open", "high", "low", "close", "adj_close", "volume")
_OPTIONAL_COLUMNS = ("dividends", "stock_splits", "capital_gains")


class PriceSourceError(RuntimeError):
    """Raised when a price download is empty, partial or malformed."""


@dataclass(frozen=True)
class PriceDownloadConfig:
    start: date
    end: date
    batch_size: int = 50
    interval: str = "1d"
    auto_adjust: bool = False
    repair: bool = False
    actions: bool = True

    def __post_init__(self) -> None:
        if self.start >= self.end:
            raise ValueError("start must precede the exclusive end date.")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive.")


def download_prices(
    symbols: list[str],
    output: Path,
    config: PriceDownloadConfig,
    *,
    overwrite: bool = False,
) -> tuple[Path, Path]:
    """Download a complete symbol set and persist data plus provenance manifest."""

    requested = tuple(dict.fromkeys(symbol.strip().upper() for symbol in symbols if symbol.strip()))
    if not requested:
        raise ValueError("At least one non-blank symbol is required.")

    frames: list[pd.DataFrame] = []
    missing: list[str] = []
    for start_index in range(0, len(requested), config.batch_size):
        batch = requested[start_index : start_index + config.batch_size]
        raw = yf.download(
            tickers=list(batch),
            start=config.start.isoformat(),
            end=config.end.isoformat(),
            interval=config.interval,
            group_by="ticker",
            auto_adjust=config.auto_adjust,
            repair=config.repair,
            actions=config.actions,
            threads=True,
            progress=False,
            keepna=True,
            multi_level_index=True,
            timeout=30,
        )
        for symbol in batch:
            symbol_frame = normalize_symbol_frame(raw, symbol, single_symbol=len(batch) == 1)
            if symbol_frame.empty:
                missing.append(symbol)
            else:
                frames.append(symbol_frame)

    if missing:
        raise PriceSourceError(f"No usable observations for: {', '.join(missing)}.")
    if not frames:
        raise PriceSourceError("Download returned no usable price observations.")

    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["symbol", "session_date"], kind="stable").reset_index(drop=True)
    duplicates = panel.duplicated(["symbol", "session_date"], keep=False)
    if duplicates.any():
        raise PriceSourceError("Download contains duplicate symbol-session keys.")

    retrieved_at = datetime.now(UTC)
    manifest = {
        "dataset": "yfinance_daily_prices",
        "source": "yfinance",
        "yfinance_version": version("yfinance"),
        "retrieved_at": retrieved_at.isoformat(),
        "requested_symbols": list(requested),
        "downloaded_symbol_count": panel["symbol"].nunique(),
        "row_count": len(panel),
        "first_session": panel["session_date"].min(),
        "last_session": panel["session_date"].max(),
        "configuration": _serializable_config(config),
        "known_limitations": [
            "Unofficial source without a service-level guarantee.",
            "Vendor history can be revised after this immutable local snapshot.",
            "The current static index universe creates survivorship bias.",
        ],
    }
    return write_csv_snapshot(panel, output, manifest, compress=True, overwrite=overwrite)


def normalize_symbol_frame(
    raw: pd.DataFrame, symbol: str, *, single_symbol: bool = False
) -> pd.DataFrame:
    """Normalize either supported yfinance MultiIndex orientation for one symbol."""

    if raw.empty:
        return _empty_price_frame()

    frame: pd.DataFrame
    if isinstance(raw.columns, pd.MultiIndex):
        level_zero = raw.columns.get_level_values(0)
        level_one = raw.columns.get_level_values(1)
        if symbol in level_zero:
            frame = raw.xs(symbol, axis=1, level=0, drop_level=True).copy()
        elif symbol in level_one:
            frame = raw.xs(symbol, axis=1, level=1, drop_level=True).copy()
        else:
            return _empty_price_frame()
    elif single_symbol:
        frame = raw.copy()
    else:
        return _empty_price_frame()

    frame.columns = [_normalize_column(column) for column in frame.columns]
    missing_core = set(_CORE_PRICE_COLUMNS).difference(frame.columns)
    if missing_core:
        raise PriceSourceError(
            f"{symbol} is missing core price columns: {', '.join(sorted(missing_core))}."
        )

    for column in _OPTIONAL_COLUMNS:
        if column not in frame:
            frame[column] = 0.0

    frame = frame.loc[frame["close"].notna() | frame["adj_close"].notna()].copy()
    if frame.empty:
        return _empty_price_frame()

    session_dates = pd.to_datetime(frame.index, errors="raise", utc=True).strftime("%Y-%m-%d")
    frame.insert(0, "session_date", session_dates)
    frame.insert(0, "symbol", symbol)
    columns = ["symbol", "session_date", *_CORE_PRICE_COLUMNS, *_OPTIONAL_COLUMNS]
    return frame[columns].reset_index(drop=True)


def _normalize_column(column: object) -> str:
    return str(column).strip().lower().replace(" ", "_")


def _empty_price_frame() -> pd.DataFrame:
    columns = ["symbol", "session_date", *_CORE_PRICE_COLUMNS, *_OPTIONAL_COLUMNS]
    return pd.DataFrame(columns=columns)


def _serializable_config(config: PriceDownloadConfig) -> dict[str, object]:
    serialized = asdict(config)
    serialized["start"] = config.start.isoformat()
    serialized["end"] = config.end.isoformat()
    return serialized
