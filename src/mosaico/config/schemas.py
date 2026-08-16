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
class FixedRegionConfig:
    liquidity_column: str
    volatility_column: str
    split_quantile: float
    minimum_assets_per_group: int
    minimum_periods: int
    shrinkage_strength: float
    ic_standard_deviation_floor: float
    icir_reference: float
    minimum_eligible_assets: int

    def validate(self) -> None:
        if not 0 < self.split_quantile < 1:
            raise ValueError("split_quantile deve estar entre zero e um")
        if self.minimum_assets_per_group < 3:
            raise ValueError("IC de Spearman exige ao menos três ativos por grupo")
        if self.minimum_periods < 2:
            raise ValueError("minimum_periods deve ser pelo menos dois")
        if self.shrinkage_strength < 0:
            raise ValueError("shrinkage_strength não pode ser negativa")
        if self.ic_standard_deviation_floor <= 0:
            raise ValueError("O piso do desvio-padrão deve ser positivo")
        if self.icir_reference <= 0:
            raise ValueError("icir_reference deve ser positivo")
        if self.minimum_eligible_assets < 2:
            raise ValueError("minimum_eligible_assets deve ser pelo menos dois")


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


@dataclass(frozen=True)
class FixedRegionExperimentConfig:
    experiment_id: str
    base_config_path: Path
    base: ExperimentConfig
    regions: FixedRegionConfig

    def validate(self) -> None:
        if self.experiment_id != "E200_fixed_regions":
            raise ValueError("O experimento deve usar id=E200_fixed_regions")
        self.base.validate()
        self.regions.validate()
        available = set(self.base.model.feature_columns)
        required = {self.regions.liquidity_column, self.regions.volatility_column}
        missing = sorted(required - available)
        if missing:
            raise ValueError(f"Features de segmentação ausentes do painel: {missing}")


@dataclass(frozen=True)
class FeatureVariantConfig:
    name: str
    features: tuple[str, ...]


@dataclass(frozen=True)
class SubperiodConfig:
    name: str
    start: date
    end: date


@dataclass(frozen=True)
class DiagnosticConfig:
    candidate_variant: str
    variants: tuple[FeatureVariantConfig, ...]
    subperiods: tuple[SubperiodConfig, ...]
    worst_months: int
    detractors_per_month: int
    extreme_monthly_return: float
    extreme_daily_return: float
    extreme_overnight_gap: float

    def validate(self, available_features: set[str]) -> None:
        names = [variant.name for variant in self.variants]
        if len(names) != len(set(names)):
            raise ValueError("Nomes de variantes duplicados")
        if self.candidate_variant not in names:
            raise ValueError("candidate_variant deve identificar uma variante existente")
        for variant in self.variants:
            if not variant.features:
                raise ValueError(f"Variante sem features: {variant.name}")
            missing = sorted(set(variant.features) - available_features)
            if missing:
                raise ValueError(f"Features ausentes em {variant.name}: {missing}")
        for subperiod in self.subperiods:
            if subperiod.start > subperiod.end:
                raise ValueError(f"Subperíodo inválido: {subperiod.name}")
        if self.worst_months <= 0 or self.detractors_per_month <= 0:
            raise ValueError("Quantidades da auditoria devem ser positivas")
        if min(
            self.extreme_monthly_return,
            self.extreme_daily_return,
            self.extreme_overnight_gap,
        ) <= 0:
            raise ValueError("Limites de extremos devem ser positivos")


@dataclass(frozen=True)
class DiagnosticExperimentConfig:
    experiment_id: str
    base_config_path: Path
    fixed_regions_config_path: Path
    base: ExperimentConfig
    fixed_regions: FixedRegionExperimentConfig
    diagnostics: DiagnosticConfig

    def validate(self) -> None:
        if self.experiment_id != "E120_ridge_diagnostics":
            raise ValueError("O diagnóstico deve usar id=E120_ridge_diagnostics")
        self.base.validate()
        self.fixed_regions.validate()
        self.diagnostics.validate(set(self.base.model.feature_columns))


@dataclass(frozen=True)
class ShallowTreeConfig:
    ridge_feature_columns: tuple[str, ...]
    region_feature_columns: tuple[str, ...]
    max_depth: int
    min_samples_leaf_fraction: float
    inner_min_train_months: int
    random_state: int
    minimum_assets_per_group: int
    minimum_periods: int
    shrinkage_strength: float
    ic_standard_deviation_floor: float
    icir_reference: float
    minimum_eligible_assets: int

    def validate(self, base: ExperimentConfig) -> None:
        available = set(base.model.feature_columns)
        requested = set(self.ridge_feature_columns) | set(self.region_feature_columns)
        missing = sorted(requested - available)
        if missing:
            raise ValueError(f"Features ausentes para a árvore: {missing}")
        if not self.ridge_feature_columns or not self.region_feature_columns:
            raise ValueError("Ridge e árvore exigem ao menos uma feature")
        if not 1 <= self.max_depth <= 3:
            raise ValueError("A árvore rasa deve ter profundidade entre 1 e 3")
        if not 0 < self.min_samples_leaf_fraction < 0.5:
            raise ValueError("min_samples_leaf_fraction deve estar entre zero e 0,5")
        if not 12 <= self.inner_min_train_months < base.walk_forward.train_months - 1:
            raise ValueError("inner_min_train_months incompatível com o treino externo")
        if self.minimum_assets_per_group < 3:
            raise ValueError("IC de Spearman exige ao menos três ativos por folha")
        if self.minimum_periods < 2:
            raise ValueError("minimum_periods deve ser pelo menos dois")
        if self.shrinkage_strength < 0:
            raise ValueError("shrinkage_strength não pode ser negativa")
        if self.ic_standard_deviation_floor <= 0 or self.icir_reference <= 0:
            raise ValueError("Pisos de confiança devem ser positivos")
        if self.minimum_eligible_assets < 2:
            raise ValueError("minimum_eligible_assets deve ser pelo menos dois")


@dataclass(frozen=True)
class ShallowTreeExperimentConfig:
    experiment_id: str
    base_config_path: Path
    base: ExperimentConfig
    tree: ShallowTreeConfig

    def validate(self) -> None:
        if self.experiment_id != "E300_shallow_tree":
            raise ValueError("O experimento deve usar id=E300_shallow_tree")
        self.base.validate()
        self.tree.validate(self.base)


@dataclass(frozen=True)
class RandomLeavesConfig:
    simulations: int
    random_seed: int
    parallel_jobs: int
    permute_target_within_date: bool
    significance_level: float
    primary_metric: str
    secondary_metric: str

    def validate(self) -> None:
        if self.simulations < 99:
            raise ValueError("E320 exige ao menos 99 simulações")
        if self.parallel_jobs == 0 or self.parallel_jobs < -1:
            raise ValueError("parallel_jobs deve ser -1 ou um inteiro positivo")
        if not self.permute_target_within_date:
            raise ValueError("O nulo deve preservar a distribuição temporal do alvo")
        if not 0 < self.significance_level < 0.5:
            raise ValueError("significance_level deve estar entre zero e 0,5")
        if self.primary_metric != "leaf_test_ic_spread":
            raise ValueError("Métrica primária E320 inesperada")
        if self.secondary_metric != "filter_sharpe_increment":
            raise ValueError("Métrica secundária E320 inesperada")


@dataclass(frozen=True)
class RandomLeavesExperimentConfig:
    experiment_id: str
    tree_config_path: Path
    tree_experiment: ShallowTreeExperimentConfig
    random_leaves: RandomLeavesConfig

    def validate(self) -> None:
        if self.experiment_id != "E320_random_leaves":
            raise ValueError("O experimento deve usar id=E320_random_leaves")
        self.tree_experiment.validate()
        self.random_leaves.validate()


@dataclass(frozen=True)
class CostScenarioConfig:
    name: str
    transaction_cost_bps: float
    annual_short_borrow_bps: float

    def validate(self) -> None:
        if not self.name:
            raise ValueError("Cenário de custo deve ter nome")
        if self.transaction_cost_bps < 0 or self.annual_short_borrow_bps < 0:
            raise ValueError("Custos e borrow não podem ser negativos")


@dataclass(frozen=True)
class PortfolioConstructionConfig:
    tail_fraction: float
    minimum_holdings_per_side: int
    minimum_liquidity_zscore: float
    gross_exposure: float
    maximum_position: float
    maximum_leaf_gross_exposure: float
    maximum_leaf_gross_exposure_levels: tuple[float, ...]
    maximum_market_hedge: float
    covariance_lookback_months: int
    covariance_minimum_observations: int
    covariance_variance_floor: float
    turnover_limit_levels: tuple[float, ...]
    optimizer_alpha_scale: float
    optimizer_risk_aversion: float
    optimizer_turnover_penalty: float
    primary_cost_scenario: str
    cost_scenarios: tuple[CostScenarioConfig, ...]

    def validate(self) -> None:
        if not 0 < self.tail_fraction < 0.5:
            raise ValueError("tail_fraction deve estar entre zero e 0,5")
        if self.minimum_holdings_per_side < 2:
            raise ValueError("São necessários ao menos dois ativos por lado")
        if self.gross_exposure <= 0:
            raise ValueError("gross_exposure deve ser positiva")
        if not 0 < self.maximum_position <= self.gross_exposure / 2.0:
            raise ValueError("maximum_position incompatível com a exposição")
        if self.maximum_leaf_gross_exposure <= 0:
            raise ValueError("Limite por folha deve ser positivo")
        if (
            not self.maximum_leaf_gross_exposure_levels
            or self.maximum_leaf_gross_exposure_levels[0]
            != self.maximum_leaf_gross_exposure
            or tuple(sorted(self.maximum_leaf_gross_exposure_levels))
            != self.maximum_leaf_gross_exposure_levels
        ):
            raise ValueError("Hierarquia de limites por folha inválida")
        if self.maximum_market_hedge <= 0:
            raise ValueError("Limite do hedge de mercado deve ser positivo")
        if self.covariance_lookback_months < 12:
            raise ValueError("Covariância exige pelo menos 12 meses")
        if not 3 <= self.covariance_minimum_observations <= self.covariance_lookback_months:
            raise ValueError("Observações mínimas incompatíveis com o lookback")
        if self.covariance_variance_floor <= 0:
            raise ValueError("Piso de variância deve ser positivo")
        if not self.turnover_limit_levels or min(self.turnover_limit_levels) <= 0:
            raise ValueError("Limites de turnover inválidos")
        if tuple(sorted(self.turnover_limit_levels)) != self.turnover_limit_levels:
            raise ValueError("Limites de turnover devem estar em ordem crescente")
        if min(
            self.optimizer_alpha_scale,
            self.optimizer_risk_aversion,
            self.optimizer_turnover_penalty,
        ) < 0:
            raise ValueError("Parâmetros do otimizador não podem ser negativos")
        names = [scenario.name for scenario in self.cost_scenarios]
        if len(names) != len(set(names)):
            raise ValueError("Nomes de cenários de custo duplicados")
        if self.primary_cost_scenario not in names:
            raise ValueError("Cenário de custo primário não foi definido")
        for scenario in self.cost_scenarios:
            scenario.validate()
        side_exposure = self.gross_exposure / 2.0
        if self.minimum_holdings_per_side * self.maximum_position < side_exposure:
            raise ValueError("Limite por ativo torna a exposição lateral inviável")


@dataclass(frozen=True)
class PortfolioExperimentConfig:
    experiment_id: str
    tree_config_path: Path
    tree_experiment: ShallowTreeExperimentConfig
    portfolio_construction: PortfolioConstructionConfig

    def validate(self) -> None:
        if self.experiment_id != "E400_420_portfolio_construction":
            raise ValueError("O bloco deve usar id=E400_420_portfolio_construction")
        self.tree_experiment.validate()
        self.portfolio_construction.validate()


@dataclass(frozen=True)
class FinalValidationParameters:
    primary_strategy: str
    internal_benchmark: str
    newey_west_lags: int
    bootstrap_simulations: int
    bootstrap_block_months: int
    bootstrap_seed: int
    confidence_level: float
    annualization_periods: int
    expected_trial_count: int
    cdi_sgs_series: int
    cdi_cache_filename: str
    extreme_trim_months: int

    def validate(self) -> None:
        if self.primary_strategy != "e400_equal_weight":
            raise ValueError("A estratégia primária E500 deve permanecer E400")
        if self.internal_benchmark != "tree_filter":
            raise ValueError("Benchmark interno E500 inesperado")
        if self.newey_west_lags < 0:
            raise ValueError("Defasagens Newey-West não podem ser negativas")
        if self.bootstrap_simulations < 1_000:
            raise ValueError("E500 exige ao menos 1.000 amostras bootstrap")
        if self.bootstrap_block_months < 2:
            raise ValueError("Bootstrap deve preservar blocos de ao menos dois meses")
        if not 0.8 < self.confidence_level < 1.0:
            raise ValueError("Nível de confiança inválido")
        if self.annualization_periods <= 1:
            raise ValueError("Fator de anualização inválido")
        if self.expected_trial_count < 2:
            raise ValueError("DSR exige múltiplas variantes")
        if self.cdi_sgs_series != 4391:
            raise ValueError("E500 usa o CDI mensal oficial SGS 4391")
        if not self.cdi_cache_filename:
            raise ValueError("Arquivo de cache do CDI é obrigatório")
        if self.extreme_trim_months < 1:
            raise ValueError("Auditoria de extremos exige ao menos um mês")


@dataclass(frozen=True)
class FinalValidationExperimentConfig:
    experiment_id: str
    diagnostic_config_path: Path
    random_leaves_config_path: Path
    portfolio_config_path: Path
    diagnostics: DiagnosticExperimentConfig
    random_leaves: RandomLeavesExperimentConfig
    portfolio: PortfolioExperimentConfig
    validation: FinalValidationParameters

    def validate(self) -> None:
        if self.experiment_id != "E500_final_validation":
            raise ValueError("A validação final deve usar id=E500_final_validation")
        self.diagnostics.validate()
        self.random_leaves.validate()
        self.portfolio.validate()
        self.validation.validate()
        if (
            self.diagnostics.base.data != self.portfolio.tree_experiment.base.data
            or self.random_leaves.tree_experiment != self.portfolio.tree_experiment
        ):
            raise ValueError("E500 exige dados e árvore idênticos aos experimentos anteriores")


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


def load_fixed_region_config(path: str | Path) -> FixedRegionExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    base_config_path = config_path.parent / Path(str(experiment["base_config"]))
    regions = FixedRegionConfig(**raw["fixed_regions"])
    config = FixedRegionExperimentConfig(
        experiment_id=str(experiment["id"]),
        base_config_path=base_config_path,
        base=load_config(base_config_path),
        regions=regions,
    )
    config.validate()
    return config


def load_diagnostic_config(path: str | Path) -> DiagnosticExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    base_path = config_path.parent / Path(str(experiment["base_config"]))
    fixed_path = config_path.parent / Path(str(experiment["fixed_regions_config"]))
    diagnostic_raw = raw["diagnostics"]
    variants = tuple(
        FeatureVariantConfig(
            name=str(variant["name"]),
            features=tuple(str(feature) for feature in variant["features"]),
        )
        for variant in diagnostic_raw["variants"]
    )
    subperiods = tuple(
        SubperiodConfig(
            name=str(subperiod["name"]),
            start=_as_date(subperiod["start"]),
            end=_as_date(subperiod["end"]),
        )
        for subperiod in diagnostic_raw["subperiods"]
    )
    diagnostics = DiagnosticConfig(
        candidate_variant=str(diagnostic_raw["candidate_variant"]),
        variants=variants,
        subperiods=subperiods,
        worst_months=int(diagnostic_raw["worst_months"]),
        detractors_per_month=int(diagnostic_raw["detractors_per_month"]),
        extreme_monthly_return=float(diagnostic_raw["extreme_monthly_return"]),
        extreme_daily_return=float(diagnostic_raw["extreme_daily_return"]),
        extreme_overnight_gap=float(diagnostic_raw["extreme_overnight_gap"]),
    )
    config = DiagnosticExperimentConfig(
        experiment_id=str(experiment["id"]),
        base_config_path=base_path,
        fixed_regions_config_path=fixed_path,
        base=load_config(base_path),
        fixed_regions=load_fixed_region_config(fixed_path),
        diagnostics=diagnostics,
    )
    config.validate()
    return config


def load_shallow_tree_config(path: str | Path) -> ShallowTreeExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    base_path = config_path.parent / Path(str(experiment["base_config"]))
    tree_raw = dict(raw["shallow_tree"])
    tree_raw["ridge_feature_columns"] = tuple(
        str(item) for item in tree_raw["ridge_feature_columns"]
    )
    tree_raw["region_feature_columns"] = tuple(
        str(item) for item in tree_raw["region_feature_columns"]
    )
    config = ShallowTreeExperimentConfig(
        experiment_id=str(experiment["id"]),
        base_config_path=base_path,
        base=load_config(base_path),
        tree=ShallowTreeConfig(**tree_raw),
    )
    config.validate()
    return config


def load_random_leaves_config(path: str | Path) -> RandomLeavesExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    tree_path = config_path.parent / Path(str(experiment["tree_config"]))
    config = RandomLeavesExperimentConfig(
        experiment_id=str(experiment["id"]),
        tree_config_path=tree_path,
        tree_experiment=load_shallow_tree_config(tree_path),
        random_leaves=RandomLeavesConfig(**raw["random_leaves"]),
    )
    config.validate()
    return config


def load_portfolio_experiment_config(path: str | Path) -> PortfolioExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    tree_path = config_path.parent / Path(str(experiment["tree_config"]))
    portfolio_raw = dict(raw["portfolio_construction"])
    portfolio_raw["turnover_limit_levels"] = tuple(
        float(value) for value in portfolio_raw["turnover_limit_levels"]
    )
    portfolio_raw["maximum_leaf_gross_exposure_levels"] = tuple(
        float(value)
        for value in portfolio_raw["maximum_leaf_gross_exposure_levels"]
    )
    portfolio_raw["cost_scenarios"] = tuple(
        CostScenarioConfig(
            name=str(scenario["name"]),
            transaction_cost_bps=float(scenario["transaction_cost_bps"]),
            annual_short_borrow_bps=float(scenario["annual_short_borrow_bps"]),
        )
        for scenario in portfolio_raw["cost_scenarios"]
    )
    config = PortfolioExperimentConfig(
        experiment_id=str(experiment["id"]),
        tree_config_path=tree_path,
        tree_experiment=load_shallow_tree_config(tree_path),
        portfolio_construction=PortfolioConstructionConfig(**portfolio_raw),
    )
    config.validate()
    return config


def load_final_validation_config(path: str | Path) -> FinalValidationExperimentConfig:
    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuração YAML deve ser um mapeamento")
    experiment = raw["experiment"]
    diagnostic_path = config_path.parent / Path(str(experiment["diagnostic_config"]))
    random_path = config_path.parent / Path(str(experiment["random_leaves_config"]))
    portfolio_path = config_path.parent / Path(str(experiment["portfolio_config"]))
    config = FinalValidationExperimentConfig(
        experiment_id=str(experiment["id"]),
        diagnostic_config_path=diagnostic_path,
        random_leaves_config_path=random_path,
        portfolio_config_path=portfolio_path,
        diagnostics=load_diagnostic_config(diagnostic_path),
        random_leaves=load_random_leaves_config(random_path),
        portfolio=load_portfolio_experiment_config(portfolio_path),
        validation=FinalValidationParameters(**raw["validation"]),
    )
    config.validate()
    return config
