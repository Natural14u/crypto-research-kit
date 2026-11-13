"""Incremental, bar-by-bar indicator/state primitives.

These mirror ``indicators.py`` arithmetic: rolling sums are differences of a
sequentially accumulated prefix total and a validity count, so a bar-by-bar
run and the vectorized run produce identical float values and therefore
identical signals.

The point of a second implementation is divergence detection: a strategy that
only exists in vectorized form has never been simulated the way live trading
would run it.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Optional

import numpy as np


class RollingSum:
    """Running window sum/mean over the last ``n`` values (NaN-aware)."""

    def __init__(self, n: int) -> None:
        if n <= 0:
            raise ValueError("window length must be positive")
        self.n = n
        self._total = 0.0
        self._count = 0
        self._totals: deque[float] = deque([0.0], maxlen=n + 1)
        self._counts: deque[int] = deque([0], maxlen=n + 1)

    def add(self, value: Optional[float]) -> None:
        if value is not None and math.isfinite(value):
            self._total += float(value)
            self._count += 1
        self._totals.append(self._total)
        self._counts.append(self._count)

    @property
    def ready(self) -> bool:
        return (
            len(self._totals) == self.n + 1
            and (self._counts[-1] - self._counts[0]) == self.n
        )

    @property
    def window_sum(self) -> Optional[float]:
        return self._totals[-1] - self._totals[0] if self.ready else None

    @property
    def mean(self) -> Optional[float]:
        total = self.window_sum
        return total / self.n if total is not None else None


class RollingStd:
    """Running window standard deviation (population, matching ``indicators``)."""

    def __init__(self, n: int) -> None:
        self.n = n
        self._plain = RollingSum(n)
        self._squares = RollingSum(n)

    def add(self, value: Optional[float]) -> None:
        self._plain.add(value)
        self._squares.add(value * value if value is not None else None)

    def _ready(self) -> bool:
        return self._plain.ready and self._squares.ready

    @property
    def value(self) -> Optional[float]:
        if not self._ready():
            return None
        total = self._plain.window_sum
        total_sq = self._squares.window_sum
        if total is None or total_sq is None:
            return None
        mean = total / self.n
        variance = max(total_sq / self.n - mean * mean, 0.0)
        return math.sqrt(variance)


class RollingMax:
    """Monotonic-deque rolling maximum over the last ``n`` finite values."""

    def __init__(self, n: int) -> None:
        if n <= 0:
            raise ValueError("window length must be positive")
        self.n = n
        self._index = -1
        self._seen = 0
        self._values: deque[tuple[int, float]] = deque()

    def add(self, value: float) -> None:
        self._index += 1
        self._seen += 1
        while self._values and self._values[-1][1] <= value:
            self._values.pop()
        self._values.append((self._index, value))
        cutoff = self._index - self.n
        while self._values and self._values[0][0] <= cutoff:
            self._values.popleft()

    @property
    def value(self) -> Optional[float]:
        if self._seen < self.n or not self._values:
            return None
        return self._values[0][1]


class RollingMin:
    """Monotonic-deque rolling minimum over the last ``n`` finite values."""

    def __init__(self, n: int) -> None:
        if n <= 0:
            raise ValueError("window length must be positive")
        self.n = n
        self._index = -1
        self._seen = 0
        self._values: deque[tuple[int, float]] = deque()

    def add(self, value: float) -> None:
        self._index += 1
        self._seen += 1
        while self._values and self._values[-1][1] >= value:
            self._values.pop()
        self._values.append((self._index, value))
        cutoff = self._index - self.n
        while self._values and self._values[0][0] <= cutoff:
            self._values.popleft()

    @property
    def value(self) -> Optional[float]:
        if self._seen < self.n or not self._values:
            return None
        return self._values[0][1]


class PrevValue:
    """Value ``n`` bars ago (NaN/None until the window is full)."""

    def __init__(self, n: int) -> None:
        self.n = n
        self._history: deque[float] = deque(maxlen=n + 1)

    def add(self, value: Optional[float]) -> None:
        self._history.append(math.nan if value is None else float(value))

    @property
    def value(self) -> Optional[float]:
        if len(self._history) < self.n + 1:
            return None
        value = self._history[0]
        return value if math.isfinite(value) else None


def ratio(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    if numerator is None or denominator is None or denominator <= 0.0:
        return None
    return numerator / denominator


def above(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and a > b


def below(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and a < b


def at_least(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and a >= b


def at_most(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and a <= b


def between(value: Optional[float], low: float, high: float) -> bool:
    return value is not None and low <= value <= high


class PositionState:
    """Boolean long/short hold state driven by entry/exit triggers.

    Entry wins over exit on the same bar, matching ``series.hold_mask``.
    """

    def __init__(self) -> None:
        self.long = False
        self.short = False

    def update(
        self,
        entry_long: bool,
        exit_long: bool,
        entry_short: bool,
        exit_short: bool,
    ) -> int:
        if entry_long:
            self.long = True
        elif exit_long:
            self.long = False
        if entry_short:
            self.short = True
        elif exit_short:
            self.short = False
        if self.long and not self.short:
            return 1
        if self.short and not self.long:
            return -1
        return 0


def finalize(
    targets: list[int], families: dict[str, list[bool]]
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    return (
        np.asarray(targets, dtype=np.int8),
        {key: np.asarray(values, dtype=bool) for key, values in families.items()},
    )
