"""Fantasy scoring. Standard AFL Fantasy points are the default for every ranking."""
from __future__ import annotations

import pandas as pd

STANDARD_SCORING: dict[str, float] = {
    "kicks": 3,
    "handballs": 2,
    "marks": 3,
    "tackles": 4,
    "hitouts": 1,
    "goals": 6,
    "behinds": 1,
    "frees_for": 1,
    "frees_against": -3,
}


def fantasy_points(stats: pd.DataFrame, scoring: dict[str, float] | None = None) -> pd.Series:
    """Score each row of raw stats. Missing stat columns count as zero."""
    scoring = scoring or STANDARD_SCORING
    total = pd.Series(0.0, index=stats.index)
    for stat, weight in scoring.items():
        if stat in stats:
            total = total + stats[stat].fillna(0) * weight
    return total
