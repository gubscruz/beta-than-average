"""Create a dated, auditable snapshot of the current Ibovespa universe."""

from __future__ import annotations

import base64
import json
import re
import urllib.request
import zipfile
from datetime import UTC, date, datetime
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd

from beta_than_average.data.snapshots import sha256_bytes, write_csv_snapshot

IBOVESPA_PAGE_URL = (
    "https://sistemaswebb3-listados.b3.com.br/indexPage/day/IBOV?language=pt-br"
)
IBOVESPA_API_URL = (
    "https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/GetPortfolioDay/"
)
B3_SECTOR_PAGE_URL = (
    "https://sistemaswebb3-listados.b3.com.br/"
    "listedCompaniesPage/#industry-classification"
)
B3_SECTOR_API_URL = (
    "https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/"
    "GetDownloadIndustryClassification/"
)


class UniverseSourceError(RuntimeError):
    """Raised when an external universe source is missing or malformed."""


def snapshot_ibovespa_universe(
    output: Path,
    *,
    as_of: date | None = None,
    overwrite: bool = False,
) -> tuple[Path, Path]:
    """Fetch the current Ibovespa portfolio and B3 sector classification."""

    portfolio_payload = _fetch_b3_api(
        IBOVESPA_API_URL,
        {
            "language": "pt-br",
            "pageNumber": 1,
            "pageSize": 200,
            "index": "IBOV",
            "segment": "1",
        },
    )
    sector_payload = _fetch_b3_api(B3_SECTOR_API_URL, {"language": "pt-br"})
    constituents, portfolio_date = parse_ibovespa_sources(
        portfolio_payload, sector_payload
    )
    retrieved_at = datetime.now(UTC)
    snapshot_date = as_of or retrieved_at.date()
    constituents.insert(0, "snapshot_date", snapshot_date.isoformat())

    manifest = {
        "dataset": "current_ibovespa_constituents",
        "snapshot_date": snapshot_date.isoformat(),
        "portfolio_reference_date": portfolio_date.isoformat(),
        "membership_source_url": IBOVESPA_PAGE_URL,
        "sector_source_url": B3_SECTOR_PAGE_URL,
        "source_retrieved_at": retrieved_at.isoformat(),
        "membership_source_sha256": sha256_bytes(portfolio_payload),
        "sector_source_sha256": sha256_bytes(sector_payload),
        "row_count": len(constituents),
        "known_limitation": (
            "Current Ibovespa membership and sector labels are applied retrospectively, "
            "which creates survivorship and classification look-ahead biases."
        ),
    }
    return write_csv_snapshot(
        constituents,
        output,
        manifest,
        compress=False,
        overwrite=overwrite,
    )


def parse_ibovespa_sources(
    portfolio_payload: bytes, sector_payload: bytes
) -> tuple[pd.DataFrame, date]:
    """Combine B3 index members with the exchange's sector classification."""

    portfolio = _decode_b3_json(portfolio_payload)
    if not isinstance(portfolio, dict) or not {"header", "results"}.issubset(portfolio):
        raise UniverseSourceError("The Ibovespa response has no header or results.")
    results = portfolio["results"]
    if not isinstance(results, list) or not results:
        raise UniverseSourceError("The Ibovespa response contains no constituents.")
    try:
        portfolio_date = datetime.strptime(portfolio["header"]["date"], "%d/%m/%y").date()
    except (KeyError, TypeError, ValueError) as error:
        raise UniverseSourceError("The Ibovespa portfolio date is invalid.") from error

    required = {"cod", "asset", "type", "part", "theoricalQty"}
    if any(not required.issubset(row) for row in results):
        raise UniverseSourceError("The Ibovespa response has incomplete constituent rows.")
    members = pd.DataFrame(results)
    members = members.rename(
        columns={
            "cod": "source_symbol",
            "asset": "security",
            "type": "share_type",
            "part": "index_weight_percent",
            "theoricalQty": "theoretical_quantity",
        }
    )
    members["source_symbol"] = members["source_symbol"].astype(str).str.strip()
    members["symbol"] = members["source_symbol"] + ".SA"
    members["security"] = members["security"].astype(str).str.strip()
    members["share_type"] = (
        members["share_type"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    )
    members["index_weight_percent"] = pd.to_numeric(
        members["index_weight_percent"].astype(str).str.replace(",", ".", regex=False),
        errors="raise",
    )
    members["theoretical_quantity"] = pd.to_numeric(
        members["theoretical_quantity"].astype(str).str.replace(".", "", regex=False),
        errors="raise",
    ).astype("int64")
    members["issuer_code"] = members["source_symbol"].str.replace(r"\d+$", "", regex=True)

    sectors = parse_b3_sector_xlsx(sector_payload)
    members = members.merge(sectors, on="issuer_code", how="left", validate="many_to_one")
    missing_sector = members.loc[members["sector"].isna(), "source_symbol"].tolist()
    if missing_sector:
        raise UniverseSourceError(
            "B3 sector classification is missing for: " + ", ".join(missing_sector)
        )
    if members["symbol"].duplicated().any() or members["symbol"].eq(".SA").any():
        raise UniverseSourceError("The Ibovespa universe has blank or duplicate symbols.")

    members["portfolio_date"] = portfolio_date.isoformat()
    ordered = [
        "symbol",
        "source_symbol",
        "security",
        "issuer_code",
        "share_type",
        "sector",
        "subsector",
        "industry_segment",
        "listing_segment",
        "index_weight_percent",
        "theoretical_quantity",
        "portfolio_date",
    ]
    return (
        members[ordered].sort_values("symbol", kind="stable").reset_index(drop=True),
        portfolio_date,
    )


def parse_b3_sector_xlsx(payload: bytes) -> pd.DataFrame:
    """Read the small XLSX sector table without adding an Excel dependency."""

    namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    try:
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            shared_root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
            sheet_root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise UniverseSourceError("The B3 sector workbook is invalid.") from error

    shared = [
        "".join(node.text or "" for node in item.findall(".//x:t", namespace))
        for item in shared_root.findall("x:si", namespace)
    ]
    current = {"sector": "", "subsector": "", "industry_segment": ""}
    rows: list[dict[str, str]] = []
    for row in sheet_root.findall(".//x:row", namespace):
        values: dict[str, str] = {}
        for cell in row.findall("x:c", namespace):
            column = re.match(r"[A-Z]+", cell.attrib["r"])
            value = cell.find("x:v", namespace)
            if column is None or value is None:
                continue
            raw = value.text or ""
            values[column.group()] = shared[int(raw)] if cell.attrib.get("t") == "s" else raw
        issuer_code = values.get("F", "").strip()
        if not issuer_code or issuer_code == "CÓDIGO":
            continue
        for column, name in (("B", "sector"), ("C", "subsector"), ("D", "industry_segment")):
            if values.get(column, "").strip():
                current[name] = values[column].strip()
        if not all(current.values()):
            raise UniverseSourceError("The B3 sector workbook has an incomplete hierarchy.")
        rows.append(
            {
                "issuer_code": issuer_code,
                **current,
                "listing_segment": values.get("G", "").strip(),
            }
        )
    result = pd.DataFrame(rows)
    if result.empty or result["issuer_code"].duplicated().any():
        raise UniverseSourceError("The B3 sector workbook has no unique issuer mapping.")
    return result.sort_values("issuer_code", kind="stable").reset_index(drop=True)


def _fetch_b3_api(base_url: str, request_payload: dict[str, object]) -> bytes:
    token = base64.b64encode(
        json.dumps(request_payload, ensure_ascii=False, separators=(",", ":")).encode()
    ).decode()
    request = urllib.request.Request(
        base_url + token,
        headers={"User-Agent": "beta-than-average research/0.1 (universe snapshot)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return response.read()


def _decode_b3_json(payload: bytes) -> object:
    try:
        decoded = json.loads(payload)
        return json.loads(decoded) if isinstance(decoded, str) else decoded
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise UniverseSourceError("The B3 API response is not valid JSON.") from error
