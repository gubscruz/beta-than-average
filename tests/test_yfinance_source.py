from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from beta_than_average.data.yfinance_source import (
    PriceDownloadConfig,
    PriceSourceError,
    download_prices,
    normalize_symbol_frame,
)


def _multi_symbol_download() -> pd.DataFrame:
    dates = pd.to_datetime(["2024-01-02", "2024-01-03"])
    fields = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
    columns = pd.MultiIndex.from_product([["AAPL", "MSFT"], fields])
    values = [[100, 101, 99, 100, 99, 1000, 200, 202, 198, 201, 200, 2000]] * 2
    return pd.DataFrame(values, index=dates, columns=columns)


def test_normalize_symbol_frame_accepts_ticker_first_multiindex() -> None:
    result = normalize_symbol_frame(_multi_symbol_download(), "MSFT")

    assert result["symbol"].unique().tolist() == ["MSFT"]
    assert result["session_date"].tolist() == ["2024-01-02", "2024-01-03"]
    assert result["adj_close"].tolist() == [200, 200]
    assert result["dividends"].eq(0).all()


def test_download_prices_writes_manifest(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "beta_than_average.data.yfinance_source.yf.download",
        lambda **_: _multi_symbol_download(),
    )
    output = tmp_path / "prices.csv.gz"
    config = PriceDownloadConfig(start=date(2024, 1, 1), end=date(2024, 2, 1))

    snapshot, manifest = download_prices(["AAPL", "MSFT"], output, config)

    assert snapshot.exists()
    assert manifest.exists()
    saved = pd.read_csv(snapshot)
    assert len(saved) == 4
    assert saved[["symbol", "session_date"]].duplicated().sum() == 0


def test_download_prices_rejects_missing_symbol(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        "beta_than_average.data.yfinance_source.yf.download",
        lambda **_: _multi_symbol_download().loc[:, pd.IndexSlice[["AAPL"], :]],
    )
    config = PriceDownloadConfig(start=date(2024, 1, 1), end=date(2024, 2, 1))

    with pytest.raises(PriceSourceError, match="MSFT"):
        download_prices(["AAPL", "MSFT"], tmp_path / "prices.csv.gz", config)
