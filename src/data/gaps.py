"""Gap detection and the opt-in-only fill policy.

Default policy is ``reject``: if bars are missing, the build fails and the gap
report names them.  ``report`` proceeds with unfilled data.  ``ffill`` fills
with the previous close, marks each synthetic bar, and logs the action.  There
is no silent forward-fill anywhere in the package.
"""

from __future__ import annotations

import bisect
import logging
from enum import Enum
from typing import Sequence

from .timeframes import normalize_timeframe, timeframe_ms
from .types import Bar, Gap, GapReport

LOGGER = logging.getLogger(__name__)


class GapPolicy(str, Enum):
    REJECT = "reject"
    REPORT = "report"
    FFILL = "ffill"


class GapDetectedError(RuntimeError):
    """Raised under the default ``reject`` policy when the grid has holes."""


def detect_gaps(
    bars: Sequence[Bar],
    timeframe: str,
    *,
    expected_first_open_ms: int | None = None,
    expected_last_open_ms: int | None = None,
) -> GapReport:
    """Compare observed bars against every grid slot in the expected range.

    ``expected_first_open_ms``/``expected_last_open_ms`` are inclusive open
    timestamps.  When omitted, the observed first/last are used, so only
    interior gaps are found.
    """
    canonical = normalize_timeframe(timeframe)
    step = timeframe_ms(canonical)
    observed = sorted({bar.open_time_ms for bar in bars})

    if expected_first_open_ms is None:
        expected_first_open_ms = observed[0] if observed else None
    if expected_last_open_ms is None:
        expected_last_open_ms = observed[-1] if observed else None

    if (
        expected_first_open_ms is None
        or expected_last_open_ms is None
        or expected_last_open_ms < expected_first_open_ms
    ):
        return GapReport(
            timeframe=canonical,
            expected_first_open_ms=expected_first_open_ms,
            expected_last_open_ms=expected_last_open_ms,
            observed_bars=len(observed),
            expected_bars=0,
        )

    if expected_first_open_ms % step != 0 or expected_last_open_ms % step != 0:
        raise ValueError(
            "expected gap bounds must be aligned to the timeframe grid "
            f"({step} ms): {expected_first_open_ms}..{expected_last_open_ms}"
        )

    expected_bars = (expected_last_open_ms - expected_first_open_ms) // step + 1
    observed_set = set(observed)
    missing = [
        expected_first_open_ms + index * step
        for index in range(expected_bars)
        if expected_first_open_ms + index * step not in observed_set
    ]

    gaps: list[Gap] = []
    run_start: int | None = None
    run_last: int | None = None
    for missing_open in missing:
        if run_start is None:
            run_start = missing_open
            run_last = missing_open
            continue
        assert run_last is not None
        if missing_open == run_last + step:
            run_last = missing_open
            continue
        gaps.append(_make_gap(observed, run_start, run_last, step))
        run_start = run_last = missing_open
    if run_start is not None and run_last is not None:
        gaps.append(_make_gap(observed, run_start, run_last, step))

    return GapReport(
        timeframe=canonical,
        expected_first_open_ms=expected_first_open_ms,
        expected_last_open_ms=expected_last_open_ms,
        observed_bars=len(observed),
        expected_bars=expected_bars,
        gaps=tuple(gaps),
    )


def _make_gap(observed: Sequence[int], first: int, last: int, step: int) -> Gap:
    index = bisect.bisect_left(observed, first)
    previous_observed = observed[index - 1] if index > 0 else None
    next_observed = observed[index] if index < len(observed) else None
    return Gap(
        first_missing_open_ms=first,
        last_missing_open_ms=last,
        missing_bars=(last - first) // step + 1,
        previous_observed_open_ms=previous_observed,
        next_observed_open_ms=next_observed,
    )


def apply_gap_policy(
    bars: Sequence[Bar],
    report: GapReport,
    *,
    policy: str | GapPolicy,
    logger: logging.Logger | None = None,
) -> tuple[Bar, ...]:
    """Apply the gap policy.  Only ``ffill`` ever adds rows, and it logs them."""
    log = logger or LOGGER
    resolved = GapPolicy(policy)
    if report.ok:
        return tuple(bars)

    summary = (
        f"gap report: {report.missing_bars} missing {report.timeframe} bar(s) "
        f"across {len(report.gaps)} gap(s) in "
        f"{report.expected_first_open_ms}..{report.expected_last_open_ms}"
    )

    if resolved is GapPolicy.REJECT:
        details = "; ".join(
            f"{gap.first_missing_open_ms}..{gap.last_missing_open_ms} "
            f"({gap.missing_bars} bars)"
            for gap in report.gaps[:20]
        )
        raise GapDetectedError(f"{summary}; policy=reject. Gaps: {details}")

    if resolved is GapPolicy.REPORT:
        log.warning("%s; policy=report, data returned UNFILLED", summary)
        return tuple(bars)

    # Explicit opt-in only.  Fill missing slots with the previous close and
    # mark every synthetic row so downstream code can exclude it.
    log.warning("%s; policy=ffill is EXPLICITLY ENABLED, filling with previous close", summary)
    by_open = {bar.open_time_ms: bar for bar in bars}
    filled: dict[int, Bar] = dict(by_open)
    for gap in report.gaps:
        previous = by_open.get(gap.previous_observed_open_ms) if gap.previous_observed_open_ms else None
        if previous is None:
            raise GapDetectedError(
                f"{summary}; policy=ffill cannot fill leading gap at "
                f"{gap.first_missing_open_ms} because there is no previous close"
            )
        log.warning(
            "ffill: %d synthetic %s bar(s) %d..%d at previous close %r",
            gap.missing_bars,
            report.timeframe,
            gap.first_missing_open_ms,
            gap.last_missing_open_ms,
            previous.close,
        )
        step = timeframe_ms(report.timeframe)
        for index in range(gap.missing_bars):
            open_ms = gap.first_missing_open_ms + index * step
            filled[open_ms] = Bar(
                open_time_ms=open_ms,
                close_time_ms=open_ms + step,
                open=previous.close,
                high=previous.close,
                low=previous.close,
                close=previous.close,
                volume=0.0,
                synthetic=True,
            )
    return tuple(filled[key] for key in sorted(filled))
