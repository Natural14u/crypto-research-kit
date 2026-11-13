"""Candidate composition: >=3 independent signal families, and real differences."""

from __future__ import annotations

import numpy as np
import pytest

from src.strategy.candidates import CANDIDATES


@pytest.mark.parametrize("candidate", CANDIDATES, ids=lambda c: c.key)
def test_declares_at_least_three_independent_families(candidate) -> None:
    labels = candidate.family_labels
    assert len(candidate.families) >= 3
    assert len(set(labels)) >= 3
    assert len(set(spec.key for spec in candidate.families)) == len(candidate.families)
    assert all(spec.description and spec.code for spec in candidate.families)


@pytest.mark.parametrize("candidate", CANDIDATES, ids=lambda c: c.key)
def test_every_declared_family_is_emitted_and_fires(candidate, train_series) -> None:
    series = train_series["BTCUSDT"]
    bundle = candidate.vectorized(series, candidate.defaults)
    for spec in candidate.families:
        for side in ("long", "short"):
            key = f"{spec.key}_{side}"
            assert key in bundle.families, f"missing emitted family {key}"
            assert bundle.families[key].dtype == bool
            assert bundle.families[key].any(), f"family {key} never fires on train"


def test_candidates_are_structurally_different(train_series) -> None:
    series = train_series["BTCUSDT"].truncate(12000)
    bundles = {c.key: c.vectorized(series, c.defaults) for c in CANDIDATES}
    specs = {
        c.key: {(spec.family, spec.description) for spec in c.families} for c in CANDIDATES
    }
    keys = list(bundles)

    for i, left in enumerate(keys):
        for right in keys[i + 1 :]:
            # Same family taxonomy is fine (trend and vol-breakout both use
            # trend/momentum/vol/volume), but the declared constructions must
            # differ and the emitted signals must differ materially.
            assert specs[left] != specs[right], (
                f"{left} and {right} use identical family descriptions"
            )
            difference = np.mean(bundles[left].target != bundles[right].target)
            assert difference > 0.02, (
                f"{left} and {right} targets agree on {1 - difference:.1%} of bars; "
                "they are not structurally different"
            )
