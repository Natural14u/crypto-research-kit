"""Backtest engine wrapper: one place that turns a :class:`SignalBundle` into a
:class:`BacktestResult` with the full research cost model.

Every Phase-4 evaluation goes through :class:`BacktestEngine` so the market-impact
term cannot silently disappear.  The impact model is deliberately simple and
additive (Spec I §C.3):

* ``impact_bps = 1.0`` basis point **per side**, added to the 2.0 bps slippage
  assumption, i.e. total one-way transaction cost is ``5.5 + 2.0 + 1.0 = 8.5``
  bps and a round trip is 17 bps before funding.
* ``scale`` multiplies fee + slippage + impact together for the 2x cost stress,
  so the stress is genuinely 2x the *full* transaction cost, not only the fees.
* Funding is charged from historical rates and can be disabled only for the
  audit comparison (``charge_funding=False``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from src.strategy.backtest import BacktestResult, run_backtest
from src.strategy.costs import BYBIT_DEFAULTS, CostModel
from src.strategy.series import BarSeries, SignalBundle

#: Research assumption, not a venue-published number.  One basis point per side
#: is small relative to the 2.0 bps slippage assumption but non-zero, so the
#: harness actually exercises an impact term.
IMPACT_BPS: float = 1.0


@dataclass(frozen=True, slots=True)
class EngineConfig:
    """Cost configuration for the Phase-4 evaluator."""

    cost: CostModel = BYBIT_DEFAULTS
    impact_bps: float = IMPACT_BPS

    def effective_cost(self, scale: float = 1.0) -> CostModel:
        """Return the concrete cost model for a run.

        ``scale`` is applied to the **full** one-way cost (fee + slippage +
        impact); ``scale=2.0`` is the gate's 2x fee/slippage stress.
        """
        if scale < 0.0:
            raise ValueError("cost scale must be non-negative")
        return CostModel(
            fee_bps=self.cost.fee_bps * scale,
            slippage_bps=(self.cost.slippage_bps + self.impact_bps) * scale,
            charge_funding=self.cost.charge_funding,
        )


class BacktestEngine:
    """Runs one candidate signal bundle through the shared cost model."""

    def __init__(self, config: EngineConfig | None = None) -> None:
        self.config = config or EngineConfig()

    def run(
        self,
        series: BarSeries,
        bundle: SignalBundle,
        *,
        scale: float = 1.0,
        charge_funding: bool | None = None,
    ) -> BacktestResult:
        cost = self.config.effective_cost(scale)
        if charge_funding is not None:
            cost = replace(cost, charge_funding=charge_funding)
        return run_backtest(series, bundle, cost=cost)

    def cost_for(self, scale: float = 1.0) -> CostModel:
        """Expose the concrete cost so trade extraction uses identical rates."""
        return self.config.effective_cost(scale)
