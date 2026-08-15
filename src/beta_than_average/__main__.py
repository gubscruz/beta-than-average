"""Small command-line checks for research governance."""

from __future__ import annotations

import argparse
from pathlib import Path

from beta_than_average.contracts import ContractError, ExperimentContract


def main() -> int:
    parser = argparse.ArgumentParser(prog="beta-than-average")
    subparsers = parser.add_subparsers(dest="command", required=True)
    contract_parser = subparsers.add_parser("check-contract")
    contract_parser.add_argument("path", type=Path)
    args = parser.parse_args()

    if args.command == "check-contract":
        return _check_contract(args.path)
    return 1


def _check_contract(path: Path) -> int:
    try:
        contract = ExperimentContract.load(path)
    except (ContractError, OSError) as error:
        print(f"invalid: {error}")
        return 2

    unresolved = contract.unresolved_paths()
    print(f"id: {contract.experiment_id}")
    print(f"status: {contract.status}")
    if unresolved:
        print("unresolved:")
        for field in unresolved:
            print(f"- {field}")
    else:
        print("unresolved: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
