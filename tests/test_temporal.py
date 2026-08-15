import pandas as pd
import pytest

from beta_than_average.temporal import TemporalValidationError, validate_point_in_time_panel


def _valid_panel() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "asset_id": ["B", "A"],
            "as_of_date": ["2024-01-30", "2024-01-30"],
            "feature_available_at": ["2024-01-29", "2024-01-30"],
            "decision_date": ["2024-01-31", "2024-01-31"],
            "execution_date": ["2024-02-01", "2024-02-01"],
            "label_end_date": ["2024-02-29", "2024-02-29"],
        }
    )


def test_valid_panel_is_normalized_and_sorted() -> None:
    result = validate_point_in_time_panel(
        _valid_panel(), feature_available_at=("feature_available_at",)
    )

    assert result["asset_id"].tolist() == ["A", "B"]
    assert isinstance(result["decision_date"].dtype, pd.DatetimeTZDtype)


def test_future_feature_is_rejected() -> None:
    panel = _valid_panel()
    panel.loc[0, "feature_available_at"] = "2024-02-02"

    with pytest.raises(TemporalValidationError, match="feature_available_at"):
        validate_point_in_time_panel(panel, feature_available_at=("feature_available_at",))


def test_duplicate_asset_decision_key_is_rejected() -> None:
    panel = pd.concat([_valid_panel(), _valid_panel().iloc[[0]]], ignore_index=True)

    with pytest.raises(TemporalValidationError, match="Duplicate asset-decision"):
        validate_point_in_time_panel(panel)


def test_label_must_end_after_execution() -> None:
    panel = _valid_panel()
    panel.loc[0, "label_end_date"] = panel.loc[0, "execution_date"]

    with pytest.raises(TemporalValidationError, match="execution_date < label_end_date"):
        validate_point_in_time_panel(panel)
