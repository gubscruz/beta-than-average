from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class DataConfig:
    source: str
    start: date
    end: date
    market_ticker: str
    auto_adjust: bool
    candidate_tickers: tuple[str, ...]
    minimum_history_days: int
    minimum_price_brl: float
    minimum_median_traded_value_brl: float
    maximum_assets: int


@dataclass(frozen=True)
class FeatureConfig:
    volatility_lookback_days: int
    beta_lookback_days: int
    momentum_lookback_days: int
    momentum_skip_days: int
    liquidity_lookback_days: int
    winsor_lower_quantile: float
    winsor_upper_quantile: float
    minimum_cross_section: int
    earnings_to_price_enabled: bool


@dataclass(frozen=True)
class WalkForwardConfig:
    train_months: int
    validation_months: int
    test_months: int
    step_months: int
    expanding_train: bool


@dataclass(frozen=True)
class ModelConfig:
    ridge_alpha: float
    feature_columns: tuple[str, ...]


@dataclass(frozen=True)
class PortfolioConfig:
    tail_fraction: float
    gross_exposure: float
    transaction_cost_bps: float


@dataclass(frozen=True)
class OutputConfig:
    raw_directory: Path
    processed_directory: Path
    artifacts_directory: Path


@dataclass(frozen=True)
class ExperimentConfig:
    experiment_id: str
    seed: int
    timezone: str
    data: DataConfig
    features: FeatureConfig
    walk_forward: WalkForwardConfig
    model: ModelConfig
    portfolio: PortfolioConfig
    outputs: OutputConfig

    def validate(self) -> None:
        if self.experiment_id != "E000_contract":
            raise ValueError("O primeiro contrato deve usar experiment.id=E000_contract")
        if self.data.source != "yfinance":
            raise ValueError("O MVP inicial suporta somente source=yfinance")
        if self.data.start >= self.data.end:
            raise ValueError("data.start deve preceder data.end")
        if len(set(self.data.candidate_tickers)) != len(self.data.candidate_tickers):
            raise ValueError("candidate_tickers contém duplicatas")
        if self.features.earnings_to_price_enabled:
            raise ValueError("E/P não pode ser ativado sem uma fonte fundamental point-in-time")
        if not 0 <= self.features.winsor_lower_quantile < 0.5:
            raise ValueError("winsor_lower_quantile inválido")
        if not 0.5 < self.features.winsor_upper_quantile <= 1:
            raise ValueError("winsor_upper_quantile inválido")
        if self.features.momentum_skip_days >= self.features.momentum_lookback_days:
            raise ValueError("momentum_skip_days deve ser menor que o lookback")
        if (
            min(
                self.walk_forward.train_months,
                self.walk_forward.validation_months,
                self.walk_forward.test_months,
                self.walk_forward.step_months,
            )
            <= 0
        ):
            raise ValueError("Janelas walk-forward devem ser positivas")
        if not 0 < self.portfolio.tail_fraction < 0.5:
            raise ValueError("tail_fraction deve estar entre zero e 0,5")
        if self.portfolio.gross_exposure <= 0:
            raise ValueError("gross_exposure deve ser positiva")


def _as_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def load_config(path: str | Path) -> ExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")

    experiment = raw["experiment"]
    data = raw["data"]
    features = raw["features"]
    walk_forward = raw["walk_forward"]
    model = raw["model"]
    portfolio = raw["portfolio"]
    outputs = raw["outputs"]

    config = ExperimentConfig(
        experiment_id=str(experiment["id"]),
        seed=int(experiment["seed"]),
        timezone=str(experiment["timezone"]),
        data=DataConfig(
            source=str(data["source"]),
            start=_as_date(data["start"]),
            end=_as_date(data["end"]),
            market_ticker=str(data["market_ticker"]),
            auto_adjust=bool(data["auto_adjust"]),
            candidate_tickers=tuple(str(item) for item in data["candidate_tickers"]),
            minimum_history_days=int(data["minimum_history_days"]),
            minimum_price_brl=float(data["minimum_price_brl"]),
            minimum_median_traded_value_brl=float(data["minimum_median_traded_value_brl"]),
            maximum_assets=int(data["maximum_assets"]),
        ),
        features=FeatureConfig(**features),
        walk_forward=WalkForwardConfig(**walk_forward),
        model=ModelConfig(
            ridge_alpha=float(model["ridge_alpha"]),
            feature_columns=tuple(str(item) for item in model["feature_columns"]),
        ),
        portfolio=PortfolioConfig(**portfolio),
        outputs=OutputConfig(
            raw_directory=Path(outputs["raw_directory"]),
            processed_directory=Path(outputs["processed_directory"]),
            artifacts_directory=Path(outputs["artifacts_directory"]),
        ),
    )
    config.validate()
    return config
