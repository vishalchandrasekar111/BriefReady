"""Run the separate holdout assertions without changing their labels."""

import pytest

from generalisation_holdout import CASES
from test_generalisation_evaluation import review


@pytest.mark.parametrize("case", CASES, ids=[f"H{i:02d}" for i in range(1, len(CASES) + 1)])
def test_holdout(case):
    _, _, _, gate, evidence, missing = review(case)
    assert not missing and gate == case[2] and evidence, (missing, gate, evidence)
