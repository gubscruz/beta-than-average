"""Load and validate experiment contracts before results are interpreted."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_EXPERIMENT_ID = re.compile(r"^E\d{3}_[a-z0-9_]+$")
_ALLOWED_STATUSES = {"draft", "frozen", "amended"}
_UNRESOLVED_MARKERS = {"", "tbd", "todo", "pending", "a definir"}


class ContractError(ValueError):
    """Raised when an experiment contract is malformed or cannot be frozen."""


@dataclass(frozen=True)
class ExperimentContract:
    """Immutable view of a TOML experiment contract."""

    path: Path
    data: Mapping[str, Any]

    @classmethod
    def load(cls, path: str | Path) -> ExperimentContract:
        contract_path = Path(path)
        with contract_path.open("rb") as file:
            data = tomllib.load(file)
        contract = cls(path=contract_path, data=data)
        contract.validate_structure()
        return contract

    @property
    def experiment_id(self) -> str:
        return str(self.data["experiment"]["id"])

    @property
    def status(self) -> str:
        return str(self.data["experiment"]["status"]).lower()

    def validate_structure(self) -> None:
        experiment = self.data.get("experiment")
        if not isinstance(experiment, Mapping):
            raise ContractError("Missing [experiment] section.")

        experiment_id = experiment.get("id")
        if not isinstance(experiment_id, str) or not _EXPERIMENT_ID.fullmatch(experiment_id):
            raise ContractError("Experiment id must match E<3 digits>_<snake_case_name>.")

        status = experiment.get("status")
        if not isinstance(status, str) or status.lower() not in _ALLOWED_STATUSES:
            allowed = ", ".join(sorted(_ALLOWED_STATUSES))
            raise ContractError(f"Experiment status must be one of: {allowed}.")

        if self.status in {"frozen", "amended"}:
            self.require_resolved()

    def unresolved_paths(self) -> tuple[str, ...]:
        unresolved: list[str] = []

        def visit(value: Any, path: tuple[str, ...]) -> None:
            if isinstance(value, Mapping):
                for key, child in value.items():
                    visit(child, (*path, str(key)))
                return
            if isinstance(value, list):
                for index, child in enumerate(value):
                    visit(child, (*path, str(index)))
                return
            if value is None or (
                isinstance(value, str) and value.strip().lower() in _UNRESOLVED_MARKERS
            ):
                unresolved.append(".".join(path))

        visit(self.data, ())
        return tuple(unresolved)

    def require_resolved(self) -> None:
        unresolved = self.unresolved_paths()
        if unresolved:
            fields = ", ".join(unresolved)
            raise ContractError(f"Contract has unresolved fields: {fields}.")
