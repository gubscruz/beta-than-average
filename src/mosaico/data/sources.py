from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Protocol

import pandas as pd

from mosaico.config.schemas import DataConfig


class MarketDataSource(Protocol):
    def load(self, config: DataConfig, cache_directory: Path) -> pd.DataFrame: ...


class YFinancePriceSource:
    """Research-grade Yahoo downloader with an explicit, inspectable CSV cache."""

    _COLUMNS = ("open", "high", "low", "close", "volume")

    def load(self, config: DataConfig, cache_directory: Path) -> pd.DataFrame:
        cache_directory.mkdir(parents=True, exist_ok=True)
        requested = (*config.candidate_tickers, config.market_ticker)
        cached_frames: list[pd.DataFrame] = []
        missing_tickers: list[str] = []
        for ticker in requested:
            path = self._cache_path(cache_directory, ticker)
            if path.exists():
                cached_frames.append(self._read_cache(path, ticker))
            else:
                missing_tickers.append(ticker)
        if not missing_tickers:
            return pd.concat(cached_frames, ignore_index=True).sort_values(["asset", "date"])

        try:
            import yfinance as yf
        except ImportError as exc:  # pragma: no cover - exercised only without optional runtime
            raise RuntimeError("Instale as dependências do projeto para usar yfinance") from exc

        end_exclusive = config.end + timedelta(days=1)
        raw = yf.download(
            missing_tickers,
            start=config.start.isoformat(),
            end=end_exclusive.isoformat(),
            auto_adjust=config.auto_adjust,
            actions=False,
            group_by="ticker",
            progress=False,
            threads=True,
            timeout=30,
        )
        downloaded_frames: list[pd.DataFrame] = []
        unresolved: list[str] = []
        for ticker in missing_tickers:
            frame = self._extract_ticker(raw, ticker, len(missing_tickers))
            if frame.empty:
                unresolved.append(ticker)
                continue
            self._write_cache(cache_directory, ticker, frame)
            downloaded_frames.append(frame)

        # Yahoo occasionally loses symbols in a large batch. Retry each absence
        # independently; permanently unavailable/delisted symbols stay explicit.
        for ticker in unresolved:
            retry = yf.download(
                ticker,
                start=config.start.isoformat(),
                end=end_exclusive.isoformat(),
                auto_adjust=config.auto_adjust,
                actions=False,
                group_by="ticker",
                progress=False,
                threads=False,
                timeout=30,
            )
            frame = self._extract_ticker(retry, ticker, 1)
            if frame.empty:
                continue
            self._write_cache(cache_directory, ticker, frame)
            downloaded_frames.append(frame)

        all_frames = [*cached_frames, *downloaded_frames]
        downloaded = {str(frame["asset"].iloc[0]) for frame in all_frames}
        if config.market_ticker not in downloaded:
            raise RuntimeError(f"Benchmark de mercado ausente: {config.market_ticker}")
        if len(downloaded.intersection(config.candidate_tickers)) < 10:
            raise RuntimeError("Menos de dez ações foram baixadas; benchmark inviável")
        return pd.concat(all_frames, ignore_index=True).sort_values(["asset", "date"])

    def _extract_ticker(self, raw: pd.DataFrame, ticker: str, requested_count: int) -> pd.DataFrame:
        if isinstance(raw.columns, pd.MultiIndex):
            if ticker not in raw.columns.get_level_values(0):
                return pd.DataFrame()
            selected = raw[ticker].copy()
        elif requested_count == 1:
            selected = raw.copy()
        else:
            return pd.DataFrame()

        selected = selected.rename(columns=lambda value: str(value).strip().lower())
        missing = set(self._COLUMNS).difference(selected.columns)
        if missing:
            return pd.DataFrame()
        selected = selected.loc[:, list(self._COLUMNS)].dropna(subset=["open", "close"])
        selected.index = pd.to_datetime(selected.index).tz_localize(None)
        selected.index.name = "date"
        selected = selected.reset_index()
        selected["asset"] = ticker
        selected["volume"] = selected["volume"].fillna(0.0)
        return selected.loc[:, ["date", "asset", *self._COLUMNS]]

    @staticmethod
    def _cache_path(cache_directory: Path, ticker: str) -> Path:
        safe_name = ticker.replace("^", "INDEX_").replace("/", "_")
        return cache_directory / f"{safe_name}.csv"

    @staticmethod
    def _read_cache(path: Path, ticker: str) -> pd.DataFrame:
        frame = pd.read_csv(path, parse_dates=["date"])
        frame["asset"] = ticker
        return frame

    def _write_cache(self, cache_directory: Path, ticker: str, frame: pd.DataFrame) -> None:
        frame.to_csv(self._cache_path(cache_directory, ticker), index=False)
