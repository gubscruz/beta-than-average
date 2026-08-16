from pathlib import Path

import pytest

from beta_than_average.contracts import ContractError, ExperimentContract


def test_versioned_contract_is_amended_and_resolved() -> None:
    contract = ExperimentContract.load("configs/E000_contract.toml")

    assert contract.experiment_id == "E000_contract"
    assert contract.status == "amended"
    assert contract.data["scope"]["market"] == "Brazilian equities in the current Ibovespa"
    assert contract.data["scope"]["data_source"].startswith("yfinance")
    assert contract.unresolved_paths() == ()


def test_frozen_contract_rejects_unresolved_fields(tmp_path: Path) -> None:
    path = tmp_path / "contract.toml"
    path.write_text(
        '[experiment]\nid = "E001_test"\nstatus = "frozen"\n[scope]\nmarket = "TBD"\n',
        encoding="utf-8",
    )

    with pytest.raises(ContractError, match="scope.market"):
        ExperimentContract.load(path)


def test_contract_rejects_nonstandard_id(tmp_path: Path) -> None:
    path = tmp_path / "contract.toml"
    path.write_text('[experiment]\nid = "experiment-one"\nstatus = "draft"\n', encoding="utf-8")

    with pytest.raises(ContractError, match="Experiment id"):
        ExperimentContract.load(path)
