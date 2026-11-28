# ADR-003 — Close trading R&D; keep the repository as a research base

**Status:** **ACCEPTED** (owner decision, 2026-11-13).
**Supersedes:** nothing. **Effectively closes** ADR-001 and ADR-002 for all trading work.
**Related:** GATE-3 `gate_7e33a3a2a41a` → `fail-no-candidate-passes`;
GATE-3′ `gate_b6b3c2e81cfe` → `stop-per-preregistration`.
**Record:** commit `989b29a` (118 files, 48,716 insertions).

> **Dated amendment (2026-11-28).** The status, decision, and "Stays true" consequences above
> remain in force. This `Record` line and §6's "left at commit `989b29a`", clean working tree, and
> "no remote exists" statements describe the repository at decision time, not its current state.
> The project now has a public remote at `https://github.com/Natural14u/crypto-research-kit`,
> GitHub Pages publishing, and later product/payment commits made with explicit approval. None of
> that reopens trading R&D or authorises engine, exchange, or strategy work. The sections below are
> preserved as the 2026-11-13 record; this note is the current-state correction.

---

## 1. Context

Two research programs ran to completion in this repository:

1. **Directional 1h perpetuals** — six candidates, zero passed GATE-3. The best (`asym-trend`)
   carried +0.89 bps/trade on BTC and +5.56 bps on ETH against a 17.0 bps round trip: net
   profit factor ≈ 1.0, sign-unstable across symbols.
2. **Delta-neutral carry** — a 12-criteria pre-registration fixed before results, four policies,
   three cost tiers. No policy cleared all twelve. Static carry earned 11.06% APY at −0.30% max
   drawdown but failed the two pre-registered *isolated*-margin liquidation tests; the minimum-hold
   policies were uneconomic. Per §8 of the pre-registration and the owner's 2026-11-13 decision,
   the engine was not built.

The open question was what to do with the workspace: authorise a v2 carry pre-registration, park
carry and return to the directional program, or stop.

## 2. Decision

**Trading R&D is stopped.** The owner chose the third option:

> "C. Stop trading R&D. Keep the repo as a research base and move on."

No further strategy research, engine work, exchange integration, or paper/live trading is
authorised under this project. The repository is retained, unmodified in substance, as a
**research base**: a documented, reproducible record of what was tested, how, and what the
measurements showed.

## 3. Consequences

**Stays true:**

- `engine/` remains empty. D2/D3 are permanently undispatched. Freqtrade and ccxt remain
  uninstalled.
- No API keys, testnet probes, orders, or exchange accounts exist. Bybit testnet and key scopes
  stay `HYPOTHESIS`.
- The sealed test slice `2025-07-01 .. 2026-10-01` was never read and stays sealed.
- The data stores, manifests, harness, cost model and sealed-slice guard remain valid and
  runnable; the tests document their own behaviour.
- The two positive anomalies are recorded rather than deleted: static carry (+11.06% APY, 0.30% DD,
  rejected by the pre-registered margin *model*) and `asym-trend`'s gross edge (+15.91/+20.59 bps,
  consumed by cost).

**Accepted costs:**

- No maintenance obligation. There is no dependency lockfile; the pinned state is the installed
  set named in `README.md` §4. Tests may rot as dependencies move.
- The byproduct of stopping is that the carry question stays open at the *economics*, not the
  measurement: the numbers exist, the decision is not to pursue them.
- Repository content is frozen by default. Corrections to factual errors in the record are still
  allowed; new research is not.

## 4. What would reopen this

Only a new, explicit owner decision, followed by a **new dated pre-registration** that names the
changed model choices and discloses what was already observed (the 2024–2025 liquidation path, the
~1.4%-of-hours 3σ detector firing rate, and the B/C trip-count instability across cost tiers).

This ADR does not pre-authorise that work, and nothing in the repository should be read as a
standing invitation to resume it.

## 5. Where to start reading

- `README.md` — top-level synthesis, assets, reproduce commands, do-not-do list.
- `analysis/STATUS.md` — canonical state of both programs and every open defect.
- `analysis/gate3prime-preregistration.md` — the pre-registration template, unchanged.

## 6. What "move on" means operationally

- Orca run `run_a144a57d51a4` and task `task_79f0041bf27d` are closed; no new dispatch.
- The repository is left at commit `989b29a` with a clean working tree.
- No remote exists, so the record is local-only until a separate decision creates one.
