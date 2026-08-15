"""Point-in-time validation for asset-date research panels."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


class TemporalValidationError(ValueError):
    """Raised when a panel violates temporal or key invariants."""


@dataclass(frozen=True)
class PanelSchema:
    """Column names required to prove when observations and labels exist."""

    asset: str = "asset_id"
    as_of: str = "as_of_date"
    decision: str = "decision_date"
    execution: str = "execution_date"
    label_end: str = "label_end_date"

    @property
    def required_columns(self) -> tuple[str, ...]:
        return (self.asset, self.as_of, self.decision, self.execution, self.label_end)


DEFAULT_PANEL_SCHEMA = PanelSchema()


def validate_point_in_time_panel(
    panel: pd.DataFrame,
    *,
    schema: PanelSchema = DEFAULT_PANEL_SCHEMA,
    feature_available_at: tuple[str, ...] = (),
) -> pd.DataFrame:
    """Return a normalized copy after enforcing point-in-time invariants.

    The function proves only timestamp consistency. It does not certify the vendor's
    historical snapshots or publication dates; those remain data-source obligations.
    """

    required = (*schema.required_columns, *feature_available_at)
    missing = sorted(set(required).difference(panel.columns))
    if missing:
        raise TemporalValidationError(f"Missing required columns: {', '.join(missing)}.")

    normalized = panel.copy()
    date_columns = (*schema.required_columns[1:], *feature_available_at)
    for column in date_columns:
        normalized[column] = pd.to_datetime(normalized[column], errors="raise", utc=True)

    if normalized[schema.asset].isna().any():
        raise TemporalValidationError(f"{schema.asset} contains missing values.")

    null_date_columns = [column for column in date_columns if normalized[column].isna().any()]
    if null_date_columns:
        raise TemporalValidationError(
            f"Timestamp columns contain missing values: {', '.join(null_date_columns)}."
        )

    key = [schema.asset, schema.decision]
    duplicate_mask = normalized.duplicated(key, keep=False)
    if duplicate_mask.any():
        examples = normalized.loc[duplicate_mask, key].head(3).to_dict("records")
        raise TemporalValidationError(f"Duplicate asset-decision keys: {examples}.")

    _require_order(normalized, schema.as_of, schema.decision, allow_equal=True)
    _require_order(normalized, schema.decision, schema.execution, allow_equal=True)
    _require_order(normalized, schema.execution, schema.label_end, allow_equal=False)

    for availability_column in feature_available_at:
        _require_order(normalized, availability_column, schema.decision, allow_equal=True)

    return normalized.sort_values(key, kind="stable").reset_index(drop=True)


def _require_order(
    panel: pd.DataFrame,
    earlier: str,
    later: str,
    *,
    allow_equal: bool,
) -> None:
    invalid = panel[earlier] > panel[later] if allow_equal else panel[earlier] >= panel[later]
    if invalid.any():
        relation = "<=" if allow_equal else "<"
        examples = panel.loc[invalid, [earlier, later]].head(3).to_dict("records")
        raise TemporalValidationError(
            f"Temporal invariant {earlier} {relation} {later} failed: {examples}."
        )
