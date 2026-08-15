from pathlib import Path

import pytest

from beta_than_average.contracts import ContractError, ExperimentContract


def test_draft_contract_reports_unresolved_decisions() -> None:
    contract = ExperimentContract.load("configs/E000_contract.toml")

    assert contract.experiment_id == "E000_contract"
    assert contract.status == "draft"
    assert contract.data["scope"]["market"] == "United States listed equities"
    assert contract.data["scope"]["data_source"].startswith("yfinance")
    assert "governance.code_revision" in contract.unresolved_paths()
    assert "governance.frozen_on" in contract.unresolved_paths()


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
    path.write_text(
        '[experiment]\nid = "experiment-one"\nstatus = "draft"\n', encoding="utf-8"
    )

    with pytest.raises(ContractError, match="Experiment id"):
        ExperimentContract.load(path)
