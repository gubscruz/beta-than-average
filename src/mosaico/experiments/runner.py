from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mosaico.config.schemas import ExperimentConfig
from mosaico.data.panel import PointInTimePanelBuilder
from mosaico.data.quality import DataQualityAuditor
from mosaico.data.sources import YFinancePriceSource
from mosaico.models.ridge import RidgeBenchmarkBacktester
from mosaico.validation.metrics import performance_table

DATE_COLUMNS = [
    "decision_date",
    "information_cutoff",
    "source_max_timestamp",
    "execution_date",
    "label_end_date",
]


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, config_path: Path) -> None:
        self.config = config
        self.config_path = config_path

    def build_data(self) -> pd.DataFrame:
        source = YFinancePriceSource()
        prices = source.load(self.config.data, self.config.outputs.raw_directory)
        panel = PointInTimePanelBuilder(self.config).build(prices)
        self.config.outputs.processed_directory.mkdir(parents=True, exist_ok=True)
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        panel.to_csv(panel_path, index=False)
        quality = DataQualityAuditor.summarize(panel)
        observed_assets = sorted(
            set(prices["asset"].astype(str)).difference({self.config.data.market_ticker})
        )
        unavailable_assets = sorted(set(self.config.data.candidate_tickers) - set(observed_assets))
        quality_payload = asdict(quality)
        quality_payload.update(
            {
                "requested_candidate_assets": len(self.config.data.candidate_tickers),
                "downloaded_candidate_assets": len(observed_assets),
                "unavailable_candidate_assets": unavailable_assets,
            }
        )
        self._write_json(
            self.config.outputs.processed_directory / "data_quality.json",
            quality_payload,
        )
        self._write_manifest("build-data", {"panel": panel_path})
        return panel

    def run_benchmark(self, rebuild_data: bool = False) -> pd.DataFrame:
        panel_path = self.config.outputs.processed_directory / "model_panel.csv"
        if rebuild_data or not panel_path.exists():
            panel = self.build_data()
        else:
            panel = pd.read_csv(panel_path, parse_dates=DATE_COLUMNS)

        result = RidgeBenchmarkBacktester(self.config).run(panel)
        artifact_dir = self.config.outputs.artifacts_directory / "E100_ridge_global"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        predictions_path = artifact_dir / "predictions.csv"
        weights_path = artifact_dir / "weights.csv"
        returns_path = artifact_dir / "monthly_returns.csv"
        metrics_path = artifact_dir / "performance_metrics.csv"
        result.predictions.to_csv(predictions_path, index=False)
        result.weights.to_csv(weights_path, index=False)
        result.monthly_returns.to_csv(returns_path, index=False)
        metrics = performance_table(result.monthly_returns)
        metrics.to_csv(metrics_path)
        self._write_manifest(
            "run-benchmark",
            {
                "predictions": predictions_path,
                "weights": weights_path,
                "returns": returns_path,
                "metrics": metrics_path,
            },
            directory=artifact_dir,
        )
        return metrics

    def _write_manifest(
        self,
        command: str,
        outputs: dict[str, Path],
        directory: Path | None = None,
    ) -> None:
        payload = {
            "experiment_id": self.config.experiment_id,
            "command": command,
            "created_at_utc": datetime.now(UTC).isoformat(),
            "config_path": str(self.config_path),
            "config_sha256": hashlib.sha256(self.config_path.read_bytes()).hexdigest(),
            "outputs": {name: str(path) for name, path in outputs.items()},
            "known_limitations": [
                "Yahoo Finance é uma fonte de pesquisa, não point-in-time auditável.",
                "A lista candidata é congelada ex post e contém survivorship/selection bias.",
                "O benchmark inicial é financeiramente neutro, mas não impõe beta ou setor zero.",
            ],
        }
        target = directory or self.config.outputs.processed_directory
        target.mkdir(parents=True, exist_ok=True)
        self._write_json(target / "manifest.json", payload)

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
