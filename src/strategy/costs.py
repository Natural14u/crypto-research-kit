"""Strategy-level cost model.

Defaults are the Bybit v5 linear USDT-perpetual schedule for a non-VIP account,
which is the venue selected in ADR-001:

* taker fee **5.5 bps** per side (market/stop fills, which is what a bar-open
  signal fill is modelled as);
* maker fee 2.0 bps per side (recorded for Phase 4's maker alternative, not
  used here);
* slippage assumption **2.0 bps** per side — a *research assumption*, not a
  Bybit-published number, chosen as a conservative cost for BTC/ETH perps;
* funding is charged from **actual historical funding rates** in
  ``data/history`` at each settlement (every 8h), never a constant.

Every number is parameterized so Phase 4 can stress it (2x fees/slippage).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CostModel:
    """Per-side fees and slippage in basis points, plus funding toggle."""

    fee_bps: float = 5.5
    slippage_bps: float = 2.0
    charge_funding: bool = True

    def __post_init__(self) -> None:
        if self.fee_bps < 0 or self.slippage_bps < 0:
            raise ValueError("fee and slippage must be non-negative")

    @property
    def one_way_bps(self) -> float:
        return self.fee_bps + self.slippage_bps

    @property
    def one_way_rate(self) -> float:
        return self.one_way_bps / 10_000.0

    def scaled(self, factor: float) -> "CostModel":
        """Return a copy with fees and slippage multiplied by ``factor``."""
        if factor < 0:
            raise ValueError("cost factor must be non-negative")
        return CostModel(
            fee_bps=self.fee_bps * factor,
            slippage_bps=self.slippage_bps * factor,
            charge_funding=self.charge_funding,
        )


#: Bybit linear USDT-perp, non-VIP, taker + research slippage assumption.
BYBIT_DEFAULTS = CostModel(fee_bps=5.5, slippage_bps=2.0, charge_funding=True)

#: Bybit maker fee, recorded for reference (Phase 4 maker-fill alternative).
BYBIT_MAKER_FEE_BPS = 2.0
