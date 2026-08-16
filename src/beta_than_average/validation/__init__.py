"""Out-of-sample predictive and portfolio validation."""

from beta_than_average.validation.inference import holm_adjust, newey_west_mean_test
from beta_than_average.validation.metrics import (
    cross_sectional_spearman,
    ic_summary,
    performance_summary,
)
from beta_than_average.validation.robustness import (
    cross_sectional_score_permutation,
    deflated_sharpe_ratio,
    moving_block_bootstrap,
)

__all__ = [
    "cross_sectional_spearman",
    "cross_sectional_score_permutation",
    "deflated_sharpe_ratio",
    "holm_adjust",
    "ic_summary",
    "newey_west_mean_test",
    "moving_block_bootstrap",
    "performance_summary",
]
