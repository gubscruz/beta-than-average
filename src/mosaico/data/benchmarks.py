from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd


class BcbCdiSource:
    """Official monthly CDI series from Banco Central do Brasil SGS."""

    API_ROOT = "https://api.bcb.gov.br/dados/serie/bcdata.sgs"

    def load(
        self,
        series: int,
        start: date,
        end: date,
        cache_path: Path,
    ) -> pd.DataFrame:
        if cache_path.exists():
            cached = pd.read_csv(cache_path, parse_dates=["date"])
            return self._validate(cached, start, end)
        query = urlencode(
            {
                "formato": "json",
                "dataInicial": start.strftime("%d/%m/%Y"),
                "dataFinal": end.strftime("%d/%m/%Y"),
            }
        )
        url = f"{self.API_ROOT}.{series}/dados?{query}"
        with urlopen(url, timeout=30) as response:  # noqa: S310 - fixed official host
            payload = json.loads(response.read().decode("utf-8"))
        frame = self.parse_payload(payload)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(cache_path, index=False)
        return self._validate(frame, start, end)

    @staticmethod
    def parse_payload(payload: object) -> pd.DataFrame:
        if not isinstance(payload, list) or not payload:
            raise ValueError("Resposta vazia ou inválida da série CDI/SGS")
        frame = pd.DataFrame(payload)
        if not {"data", "valor"}.issubset(frame.columns):
            raise ValueError("Resposta CDI/SGS sem campos data e valor")
        values = (
            frame["valor"].astype(str).str.replace(",", ".", regex=False).astype(float)
        )
        parsed = pd.DataFrame(
            {
                "date": pd.to_datetime(frame["data"], format="%d/%m/%Y"),
                "cdi_return": values / 100.0,
            }
        )
        return parsed.sort_values("date").drop_duplicates("date", keep="last")

    @staticmethod
    def _validate(frame: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
        required = {"date", "cdi_return"}
        if not required.issubset(frame.columns):
            raise ValueError(f"Cache CDI sem colunas obrigatórias: {sorted(required)}")
        clean = frame.copy()
        clean["date"] = pd.to_datetime(clean["date"])
        clean["cdi_return"] = pd.to_numeric(clean["cdi_return"], errors="coerce")
        clean = clean.dropna(subset=["date", "cdi_return"])
        clean = clean.loc[
            (clean["date"].dt.date >= start) & (clean["date"].dt.date <= end)
        ].sort_values("date")
        if clean.empty:
            raise ValueError("Série CDI não cobre o intervalo solicitado")
        if clean["date"].duplicated().any():
            raise ValueError("Série CDI contém meses duplicados")
        return clean.reset_index(drop=True)
