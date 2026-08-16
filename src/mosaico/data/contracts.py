from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

PANEL_KEY = ["decision_date", "asset"]
TEMPORAL_COLUMNS = [
    "decision_date",
    "information_cutoff",
    "source_max_timestamp",
    "execution_date",
    "label_end_date",
]


class CausalityViolation(ValueError):
    """Raised when an observation uses information unavailable at decision time."""


@dataclass(frozen=True)
class PointInTimeContract:
    """Executable temporal contract for every asset-decision observation."""

    minimum_cross_section: int

    def validate_panel(self, panel: pd.DataFrame) -> None:
        required = set(PANEL_KEY + TEMPORAL_COLUMNS)
        missing = sorted(required.difference(panel.columns))
        if missing:
            raise CausalityViolation(f"Colunas obrigatórias ausentes: {missing}")
        if panel.empty:
            raise CausalityViolation("O painel não pode estar vazio")
        if panel.duplicated(PANEL_KEY).any():
            duplicated = panel.loc[panel.duplicated(PANEL_KEY, keep=False), PANEL_KEY]
            raise CausalityViolation(
                f"Chaves ativo-data duplicadas: {duplicated.head().to_dict('records')}"
            )
        dates = panel[TEMPORAL_COLUMNS].apply(pd.to_datetime)
        if (dates["information_cutoff"] > dates["decision_date"]).any():
            raise CausalityViolation("information_cutoff ocorre depois da decisão")
        if (dates["source_max_timestamp"] > dates["information_cutoff"]).any():
            raise CausalityViolation("Feature usa observação posterior ao cutoff")
        if (dates["execution_date"] <= dates["information_cutoff"]).any():
            raise CausalityViolation("Execução deve ocorrer estritamente depois do cutoff")
        if (dates["label_end_date"] <= dates["execution_date"]).any():
            raise CausalityViolation("Fim do label deve ocorrer depois da execução")
        if "universe_frozen_before_labels" not in panel:
            raise CausalityViolation("Painel não registra congelamento causal do universo")
        if not panel["universe_frozen_before_labels"].fillna(False).astype(bool).all():
            raise CausalityViolation("Universo foi selecionado após consultar labels futuros")

        sizes = panel.groupby("decision_date", observed=True)["asset"].nunique()
        too_small = sizes[sizes < self.minimum_cross_section]
        if not too_small.empty:
            raise CausalityViolation(
                "Cross-sections abaixo do mínimo: "
                + ", ".join(f"{date}: {size}" for date, size in too_small.items())
            )

    @staticmethod
    def validate_training_cutoff(training: pd.DataFrame, as_of: pd.Timestamp) -> None:
        if training.empty:
            raise CausalityViolation("Janela de treino vazia")
        realized_at = pd.to_datetime(training["label_end_date"])
        if (realized_at >= pd.Timestamp(as_of)).any():
            raise CausalityViolation(
                "Treino contém label que ainda não estava realizado no início da próxima janela"
            )


def assert_historical_invariance(
    original: pd.DataFrame,
    extended: pd.DataFrame,
    cutoff: pd.Timestamp,
    columns: list[str],
) -> None:
    """Assert that appending future inputs cannot revise historical features."""

    key = ["decision_date", "asset"]
    left = original.loc[pd.to_datetime(original["decision_date"]) <= cutoff, key + columns]
    right = extended.loc[pd.to_datetime(extended["decision_date"]) <= cutoff, key + columns]
    left = left.sort_values(key).reset_index(drop=True)
    right = right.sort_values(key).reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right, check_dtype=False, check_exact=False, rtol=1e-12)
