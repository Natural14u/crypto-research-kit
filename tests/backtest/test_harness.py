"""Regression tests for the Phase-4 harness (Spec I2 Task 1).

The rejected Phase-4 delivery failed because nothing tested the claims the
report made.  These tests cover the five mechanisms the report depends on:

1. the sealed test slice cannot be loaded;
2. monthly slices are real calendar-month buckets (not one ``aggregate`` row);
3. a deliberately leaking candidate is caught while clean candidates are clean;
4. funding is actually charged (on/off equity differs on real data);
5. every walk-forward fold is purged by ``max(embargo, max_holding)`` and
   starts inside the validation slice.

All real-data fixtures load through the guarded split loader; the sealed slice
is never read.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.backtest.audit import (  # noqa: E402
    LookaheadInjectedCandidate,
    lookahead_evidence,
)
from src.backtest.engine import IMPACT_BPS, BacktestEngine, EngineConfig  # noqa: E402
from src.backtest.metrics import monthly_breakdown  # noqa: E402
from src.backtest.trades import TradeRecord  # noqa: E402
from src.backtest.walkforward import PurgedWalkForward  # noqa: E402
from src.strategy.candidates import CANDIDATES  # noqa: E402
from src.strategy.candidates.v2 import CANDIDATES_V2  # noqa: E402
from src.strategy.series import BarSeries  # noqa: E402
from src.strategy.splits import (  # noqa: E402
    DATA_ROOT,
    SYMBOLS,
    VALIDATION,
    SealedSliceError,
    load_slice,
)

UTC = timezone.utc


def _ms(year: int, month: int, day: int, hour: int = 12) -> int:
    return int(datetime(year, month, day, hour, tzinfo=UTC).timestamp() * 1000)


def _trade(
    entry_ms: int,
    exit_ms: int,
    net_return: float,
    *,
    symbol: str = "BTCUSDT",
    side: int = 1,
) -> TradeRecord:
    return TradeRecord(
        symbol=symbol,
        side=side,
        entry_bar=0,
        exit_bar=0,
        entry_time_ms=entry_ms,
        exit_time_ms=exit_ms,
        bars_held=1,
        funding_paid=0.0,
        net_return=net_return,
    )


@pytest.fixture(scope="module")
def validation_btc() -> BarSeries:
    assert DATA_ROOT.exists(), f"missing Phase-2b store at {DATA_ROOT}"
    return BarSeries.from_market_data(load_slice("validation", SYMBOLS[0]))


# ---------------------------------------------------------------------------
# 1. sealed-slice guard
# ---------------------------------------------------------------------------
def test_load_slice_test_is_sealed() -> None:
    with pytest.raises(SealedSliceError):
        load_slice("test", SYMBOLS[0])


# ---------------------------------------------------------------------------
# 2. monthly bucketing is real (regression for the "aggregate" fabrication)
# ---------------------------------------------------------------------------
def test_monthly_bucketing_uses_calendar_months() -> None:
    trades = [
        _trade(_ms(2024, 1, 5), _ms(2024, 1, 5), 0.10),
        _trade(_ms(2024, 1, 20), _ms(2024, 1, 20), -0.05),
        _trade(_ms(2024, 2, 10), _ms(2024, 2, 10), -0.02),
        _trade(_ms(2024, 3, 5), _ms(2024, 3, 5), 0.04),
        _trade(_ms(2024, 3, 25), _ms(2024, 3, 25), 0.06),
        # Enters in February but realises in March: bucketing must use exit time.
        _trade(_ms(2024, 2, 28, hour=23), _ms(2024, 3, 1), 0.01),
    ]

    block = monthly_breakdown(trades)
    months = block["months"]

    assert [row["month"] for row in months] == ["2024-01", "2024-02", "2024-03"]
    assert all(row["month"] != "aggregate" for row in months)
    assert block["total_months"] == 3
    assert block["positive_months"] == 2

    january, february, march = months
    assert january["trades"] == 2
    assert january["expectancy"] == pytest.approx(0.025)
    assert february["trades"] == 1
    assert february["expectancy"] == pytest.approx(-0.02)
    assert march["trades"] == 3
    assert march["expectancy"] == pytest.approx((0.04 + 0.06 + 0.01) / 3.0)
    assert march["positive_expectancy"] is True


# ---------------------------------------------------------------------------
# 3. lookahead injection is caught; clean candidates are invariant
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "candidate",
    CANDIDATES + CANDIDATES_V2,
    ids=lambda candidate: candidate.key,
)
def test_clean_candidates_are_invariant_to_future_truncation(
    candidate, validation_btc: BarSeries
) -> None:
    evidence = lookahead_evidence(candidate, validation_btc)
    assert evidence["result"] == "clean", evidence
    assert evidence["clean_candidate"]["past_equal"] is True
    assert evidence["injection_caught"] is True
    assert evidence["injected_candidate"]["past_equal"] is False


def test_deliberately_leaking_candidate_is_violated(
    validation_btc: BarSeries,
) -> None:
    leaking = LookaheadInjectedCandidate(CANDIDATES[0])
    evidence = lookahead_evidence(leaking, validation_btc)

    assert evidence["result"] != "clean"
    assert evidence["result"].startswith("violated"), evidence
    assert evidence["clean_candidate"]["past_equal"] is False


# ---------------------------------------------------------------------------
# 4. funding is actually charged on real data
# ---------------------------------------------------------------------------
def test_funding_is_charged_on_real_data(validation_btc: BarSeries) -> None:
    candidate = CANDIDATES[0]
    engine = BacktestEngine(EngineConfig(impact_bps=IMPACT_BPS))
    bundle = candidate.vectorized(validation_btc, candidate.defaults)

    on = engine.run(validation_btc, bundle, charge_funding=True)
    off = engine.run(validation_btc, bundle, charge_funding=False)

    assert on.metrics.trades > 0
    assert on.metrics.funding_paid != 0.0
    assert abs(on.metrics.final_equity - off.metrics.final_equity) > 1e-12


# ---------------------------------------------------------------------------
# 5. purge correctness and OOS windows
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("max_holding_bars", [0, 240, 500])
def test_fold_purge_and_oos_windows(max_holding_bars: int) -> None:
    embargo = 240
    expected_purge = max(embargo, max_holding_bars)
    splitter = PurgedWalkForward(
        embargo_bars=embargo,
        n_folds=4,
        max_holding_bars=max_holding_bars,
    )
    splits = splitter.splits()

    assert len(splits) == 4
    for split in splits:
        assert split.purge_bars == expected_purge
        assert split.is_oos is True
        assert split.val_start >= VALIDATION.start
        assert split.val_start >= datetime(2024, 1, 1, tzinfo=UTC)
        assert split.val_end <= VALIDATION.end
        assert split.train_start < split.train_end
        assert split.train_end + timedelta(hours=expected_purge) <= split.val_start
        assert split.embargo_bars == embargo
        assert split.max_holding_bars == max_holding_bars
