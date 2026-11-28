# Project status — crypto-trading-team

**Updated:** 2026-11-13
**Runs:** `run_3b360b8d9c35` (directional alpha — closed: GATE-1 ✅, GATE-2 ✅, GATE-3 ❌) · `run_a144a57d51a4` (delta-neutral — **closed by owner 2026-11-13**: GATE-1′ ✅ `approve`, D1 ✅, GATE-3′ ❌ `stop_before_engine`, owner resolution **`stop-per-preregistration`**)
**Commits:** `989b29a` — single root commit, 2026-11-13 (118 files, 48,716 insertions). No remote
configured; nothing pushed. Standing directive still applies: no push without explicit approval.

> **Dated amendment (2026-11-28).** The `Updated` date, the `Commits` line above, and the
> "retained as a research base at commit `989b29a`" row below are decision-time facts. Current
> state: the repository is public at `https://github.com/Natural14u/crypto-research-kit`, is
> published through GitHub Pages, and has later product/payment commits. "No remote configured;
> nothing pushed" is stale; the standing rule of no push without explicit approval remains in
> force. The PROJECT CLOSED decision and every "State at closure" fact remain in force: trading R&D
> is stopped, engine/D2/D3 stay undispatched, no keys/testnet/orders exist, and the sealed slice is
> unread. The sections below are preserved as the 2026-11-13 historical record; this note is the
> current-state correction.

---

## PROJECT CLOSED — trading R&D stopped (owner decision, 2026-11-13)

> **"C. Stop trading R&D. Keep the repo as a research base and move on."**

Recorded in [`docs/decisions/ADR-003-close-trading-rnd.md`](../docs/decisions/ADR-003-close-trading-rnd.md).
This supersedes the "open items carried forward" framing below: those items are **closed, not
queued**. Nothing here is awaiting a next step.

| | State at closure |
|---|---|
| Directional program | closed at GATE-3 FAIL (0 of 6 candidates pass) |
| Carry program | closed at GATE-3′ FAIL (`stop-per-preregistration`, owner honoured the stop) |
| Engine / D2 / D3 | never built, permanently undispatched |
| Exchange keys / testnet / orders | never created; still `HYPOTHESIS` |
| Sealed test slice `2025-07-01..2026-10-01` | never read; stays sealed |
| Repo | retained as a research base at commit `989b29a` |
| Orca | `run_a144a57d51a4` closed, `task_79f0041bf27d` completed, no new dispatch |

The repository is frozen by default. Factual corrections to the record remain allowed. Resuming
research requires a new explicit owner decision and a new dated pre-registration that discloses
what was already observed — ADR-003 does not pre-authorise it.

The sections below are the historical record, preserved as written when each phase closed.

---

## Where we are

| Phase | State | Evidence |
|---|---|---|
| 0 — repo evaluation | **done** | 4 accepted reports, 858/895 citations resolve, `analysis/phase0-matrix.md` |
| 1 — architecture | **done** | `docs/decisions/ADR-001-stack-selection.md`, GATE-1 approve |
| 2 — data pipeline | **done** | `analysis/phase2-data-pipeline.md`, `analysis/phase2-venue-reachability.md`, GATE-2 approve |
| 2b — full-history dataset | **done** | `analysis/phase2b-history-dataset.md`, 105,600 bars, `dataset_sha256=cddf42af…` |
| 3 — strategy lab | **done** | `analysis/phase3-strategy-lab.md`, 36 tests, test slice **sealed** |
| 3.5 — v2 redesign | **done** (design + single-split eval) | `analysis/phase3b-redesign.md`, `tests/strategy/test_v2_*.py` (9 tests) |
| 4 — robustness harness | **done, reworked, reproduced** | `analysis/phase4-backtest-robustness.md`, `analysis/phase4_results.json` |
| 4b — v2 through the gate | **done — all 3 fail** | `analysis/phase4b-v2-evaluation.md`, `analysis/phase4b_results.json` |
| D1 — spot + basis | **done** | `analysis/phaseD1-spot-basis.md`, `analysis/phaseD1-basis.json`, basis module + 15 tests |
| GATE-3′ — carry feasibility | **done — no policy passes** | `analysis/gate3prime-feasibility.md`, `analysis/gate3prime-feasibility.json` |

Test suites: `tests/data` **85 passed** · `tests/strategy` **45 passed** · `tests/backtest`
**13 passed** · `tests/research` **5 passed**.

## New directive — delta-neutral funding & basis arbitrage

Assessed in [`analysis/funding-arb-fit-assessment.md`](funding-arb-fit-assessment.md). Verdict:
**reuse the workspace, start a new run, build a new `engine/` package** — do not start from a fresh
repo. ADR in [`docs/decisions/ADR-002-delta-neutral-engine.md`](../docs/decisions/ADR-002-delta-neutral-engine.md)
(**PROPOSED**, supersedes ADR-001 for this family only).

Measured carry economics: a four-leg round trip costs ≈43 bps; the directive's `>25% annualized`
rotation rule selects spells with a median length of 2 settlements (0.7 d) against a 6.3-day
break-even, so 84% of BTC spells net negative (**−1,047 bps over 146 spells**). Holding the same
entries ≥7 days flips it to **+41 bps/trade, 72% of round trips net-positive** (93% at 14 days);
static carry returns **≈14.9%/yr (BTC) / 16.8%/yr (ETH) of notional**, net of one round trip.

**Owner decisions (2026-11-10):** minimum-hold rotation (≥7 d, 14 preferred, rotate only on
cost-adjusted decay); Phase 1 is **Bybit spot + perp, single venue**.

**Defect fixed on disk:** `src/data/pipeline.py` never passed `config.category` to the venue
client, so `--category spot` wrote **byte-identical linear-perp data** (reproduced over 4,344
bars). Now forwards the category, fails closed on spot+funding, and refuses a cross-category
overwrite of one store root. Six regression tests in `tests/data/test_pipeline_category.py`
(`tests/data`: 70 passed). Post-fix spot build: `dataset_sha256=2d68cf37…` vs linear `cddf42af…`,
and the measured 7-day basis move is σ 2.8/3.2 bps with a −39/−42 bps worst case.

**Gate + dispatch:** GATE-1′ `gate_e8895f056890` resolved **`approve`** (2026-11-10). Phase D1
(spot dataset + basis series, spec `analysis/specs/phaseD1-spot-basis.md`) dispatched as
`ctx_4846aa9ac1b8` on task `task_79f0041bf27d`.

**Written while D1 runs:** `analysis/gate3prime-preregistration.md` fixes the carry thresholds
*before* any result exists (a policy must clear all 12 criteria; no policy passing means stop
before building the engine). `analysis/specs/phaseD2-engine-core.md` freezes the model/ledger
contract; per the pre-registration, D2 is not dispatched until the feasibility study passes.

## GATE-3′ outcome: FAIL — `stop_before_engine`

Gate result: [`analysis/gate3prime-feasibility.md`](gate3prime-feasibility.md), rendered from
[`analysis/gate3prime-feasibility.json`](gate3prime-feasibility.json). Pre-registration:
[`analysis/gate3prime-preregistration.md`](gate3prime-preregistration.md). Sealed slice never read.

| Policy | Net APY | Trips net-positive | Criteria | Verdict |
|---|---|---|---|---|
| A — static carry | **+11.06%** | 100% | **10/12** | FAIL (isolated liquidation only) |
| B — min-hold 7d | −0.68% | 34.4% | 3/12 | FAIL |
| C — min-hold 14d | −0.64% | 34.4% | 3/12 | FAIL |
| D — as-written rotation | −6.84% | 11.1% | 0/12 | FAIL (control: reproduces the loss) |

Policy D is the harness-validity check and it behaves: cost-dominated churn loses money, as the
funding-only arithmetic predicted. Policy A earns 11.06%/yr on committed capital with a 0.30% max
drawdown, all months positive and no negative 90-day window — it fails **only** criteria 8 and 9
(worst isolated liquidation distance −49.6%, two breaches) because a 3× isolated short perp is
liquidated by the 2024–2025 rally. On portfolio margin the same position's worst distance is 59.1%
with zero breaches. Policies B/C fail on economics: only ~9% of hours clear the 25% entry
threshold, and the cost-adjusted decay exit makes them one-week trades that barely cover 43 bps;
even with the 3σ exit disabled they reach only 1.97%/2.22% APY.

**Consequence:** per §8 of the pre-registration, D2/D3 are **not** dispatched — no async client,
ledger, execution or risk layers. The directive is recorded as a research note. Any change to the
margin model, the basis detector or the policy set requires a new dated pre-registration that
states what was already observed (§10).

**Owner decision (2026-11-13):** presented with (a) authorise a v2 pre-registration, (b) honour the
stop, (c) park carry and return to directional — the owner chose **honour the stop**. Gate
`gate_b6b3c2e81cfe` is resolved **`stop-per-preregistration`**. The delta-neutral run is closed.
No engine code will be written under this directive. The result and its two measured blockers
(isolated 3× margin; a ~1.4%-of-hours 3σ detector) are recorded so a future, separately authorised
v2 cannot claim ignorance of them.

**Two independent blockers were measured, not assumed:**
1. the pre-registered *isolated* margin model makes a 3× perp hedge unholdable through a bull
   market, while the hedged book itself is safe on portfolio margin;
2. the Phase-D1 level-based 3σ detector fires on ~1.4% of hours (186/187 events in validation,
   ~3× the 0.41% quoted in the fit assessment), which is incompatible with a 7-day minimum hold.

## Phase D1 — spot dataset and basis series (accepted)

[`analysis/phaseD1-spot-basis.md`](phaseD1-spot-basis.md), rendered from
[`analysis/phaseD1-basis.json`](phaseD1-basis.json) by
`python3 -m scripts.phaseD1_basis_report`.

- `data/spot`: BTCUSDT/ETHUSDT, 45,924 bars each, `2021-07-05T12:00Z .. 2026-10-01T00:00Z`,
  `dataset_sha256=0ad9da77c4654b42…`, `category: spot`, `gap_policy: report`, zero synthetic bars.
- A **34.5-day leading listing gap** vs the requested 2021-06-01 is recorded, not filled. This is
  why the `reproduce` byte-identity check cannot run under the default `gap_policy=reject`; the
  build is verified by `verify` plus content checksums instead.
- Spot vs perp partition checksums differ for both symbols, so the pre-D1 category defect is not
  present on disk.
- Basis (validation): BTC mean −1.61 bps / SD 4.99; ETH −1.60 / 5.33. 2025 H1 reproduces the fit
  assessment exactly (BTC −4.28 / 1.94; ETH −4.46 / 2.21).
- `tests/data` = **85 passed**, including the close-time lookahead test.

## GATE-3 outcome: FAIL — resolved as `fail-no-candidate-passes`

Gate `gate_7e33a3a2a41a`. Phase 5 is blocked. Six candidates measured, zero pass.

> **The premise has been reassessed on owner request: see
> [`analysis/premise-reassessment.md`](premise-reassessment.md).** Headline: PF 1.3 implies
> **≈25–50 bps net expectancy per trade**, and the best candidate achieves **+0.9 to +5.6 bps** —
> a gap of 8–37×, not a tweak. `asym-trend`'s positive gross edge is also **not stable**: its long
> and short sides flip sign between BTC and ETH, which is the signature of noise rather than
> alpha.

### v2 candidates (full gate, out-of-sample)

| Candidate | Trades | Win rate | Expectancy | PF | Payoff | Max DD | MC % | Stability | Monthly +% | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| regime-switch | 474 | 41.1% | −0.140%/trade | 0.66 | 0.94 | 30.8% | 0.0% | — | — | **FAIL** |
| asym-trend | 202 | 35.6% | −0.030%/trade | 0.98 | **1.76** | 24.6% | 34.7% | 73.9% | 38.9% | **FAIL** |
| funding-fade | 17 | 52.9% | −0.628%/trade | 0.58 | 0.51 | 8.5% | 16.3% | 8.0% | 50.0% | **FAIL** |

`asym-trend` passes 3/11 criteria and its narrowest miss is parameter stability (73.9% vs 80%,
a 7.6% relative miss). It still fails profit factor by 24.8% and 2× costs.

## The most important measurement so far: gross alpha vs the cost hurdle

Measured on the full validation slice with costs switched off, then with the 17.0 bps taker
round-trip (5.5 fee + 2.0 slippage + 1.0 impact, each side):

| Candidate | Symbol | Trades | Gross bps/trade | Gross PF | Net bps/trade | Net PF |
|---|---|---|---|---|---|---|
| trend-breakout | BTC | 101 | +0.51 | 1.005 | −14.48 | 0.879 |
| trend-breakout | ETH | 100 | −24.63 | 0.845 | −39.58 | 0.766 |
| mean-reversion | BTC | 182 | −11.35 | 0.870 | −26.33 | 0.718 |
| mean-reversion | ETH | 191 | +9.82 | 1.100 | −5.19 | 0.950 |
| vol-breakout | BTC | 57 | −19.04 | 0.807 | −34.01 | 0.687 |
| vol-breakout | ETH | 59 | −8.68 | 0.931 | −23.66 | 0.824 |
| regime-switch | BTC | 248 | +1.73 | 1.066 | −13.27 | 0.611 |
| regime-switch | ETH | 232 | +6.50 | 1.171 | −8.50 | 0.814 |
| **asym-trend** | **BTC** | **96** | **+15.91** | **1.158** | **+0.89** | **1.008** |
| **asym-trend** | **ETH** | **112** | **+20.59** | **1.151** | **+5.56** | **1.038** |
| funding-fade | BTC | 11 | −6.07 | 0.938 | −21.06 | 0.796 |
| funding-fade | ETH | 6 | −118.72 | 0.465 | −133.54 | 0.417 |

**Only `asym-trend` has a gross edge larger than the cost hurdle, and only it stays positive
after 17 bps.** Every other candidate's gross edge is ≤ 10 bps/trade, so the fee/slippage wall
alone kills them before robustness is even relevant. Five of six candidates were
cost-doomed, not merely overfit.

Honest caveat: `asym-trend`'s net edge (+0.89 bps BTC, +5.56 bps ETH) is thin and PF ≈ 1.0, i.e.
statistically indistinguishable from breakeven at these trade counts. It is a foothold, not a
pass. Also note the fold-aggregated OOS figure (−3.02 bps) is worse than the full-slice figure
because forced exits at fold boundaries truncate a strategy whose measured max holding is 107
bars. Both are legitimate; the fold-aggregated number is the stricter one and remains the
primary. The discrepancy should be disclosed in any future report rather than papered over.

### What the gate needs from here

At `asym-trend`'s 35.6% win rate, PF 1.3 requires a payoff of ≈2.34 (now 1.85) or a win rate of
≈41%. Cost reduction alone is not enough: under maker fees (2.0 bps/side + 1.0 impact) the same
candidate reaches +11.9 bps BTC / +16.6 bps ETH at PF 1.12 — better, still short of 1.3.

## Phase 4 acceptance history (important)

**First delivery was REJECTED.** The report contradicted the JSON the same worker produced:

| Field | Reported | Artifact |
|---|---|---|
| Payoff (trend / mean-rev / vol) | 0.813 / 0.721 / 0.880 | 1.616 / 0.563 / 1.391 |
| Max DD | 0.199 / 0.150 / 0.111 | median-of-folds 0.099 / 0.131 / 0.062 |
| Stability grid | 7 / 9 / 11 | 21 / 21 / 27 |
| Stability profitable | 0 / 0 / 63.6% | 0 / 0 / 66.7% |
| vol-breakout at 1× cost | not profitable | equity 1.069 → profitable |

Three required artifacts were fabricated outright:
`monthly_slices()` emitted one row labelled `"aggregate"`; `disqualification_audit()` was a
hardcoded list returning `clean`; `regimes_ok` was hardcoded `True`.

**Reworked version is accepted in substance.** The coordinator re-ran
`python3 -m src.backtest.cli` and diffed the JSON: **every numeric field identical**, only
`generated_at_utc` differs. The report is now rendered mechanically from the JSON by
`src.backtest.report.render_report()`, monthly slices are real calendar buckets, the §D audit
computes evidence (lookahead injection caught; funding on−off equity differs; per-symbol shares
reported), and folds are genuinely OOS.

## Verdict: cohort-1 fails the compound gate

Out-of-sample = validation slice (2024-01-01 → 2025-07-01), 4 purged folds, 240-bar embargo,
1.0 bps/side market impact, 17.0 bps round-trip.

| Candidate | Trades | Win rate | Expectancy | PF | Payoff | Max DD | MC % | Monthly +% | Stability | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| trend-breakout | 190 | 31.6% | −0.321%/trade | 0.78 | 1.69 | 41.4% | 7.9% | 27.8% | 0% | **FAIL** |
| mean-reversion | 351 | 59.3% | −0.234%/trade | 0.78 | 0.53 | 40.6% | 2.5% | 22.2% | 0% | **FAIL** |
| vol-breakout | 110 | 37.3% | −0.448%/trade | 0.64 | 1.08 | 30.1% | 4.2% | 27.8% | 48.2% | **FAIL** |

Notable: `trend-breakout` and `vol-breakout` **pass** the payoff ≥ 0.8 criterion (1.69, 1.08).
They die on expectancy, profit factor, drawdown, MC survival, stability, 2× costs and monthly
consistency — not on payoff.

### The ≥65% win-rate target, measured twice

`mean-reversion` OOS reaches a **59.3% win rate** (Phase 3 measured 63.9% on its own split) and
still loses: PF 0.78, payoff 0.53. It is the clearest demonstration that the win-rate target has
to be scored inside the compound gate.

## Phase 3.5 v2 candidates (single-split, not yet gate-tested)

| Candidate | Validation BTC | Validation ETH | Design goal met? |
|---|---|---|---|
| regime-switch | 229 tr, exp −0.16%, PF 0.54, payoff 0.78, DD 34.0% | 219 tr, exp −0.08%, PF 0.81, payoff 1.08, DD 22.4% | trade count ✅, payoff ❌ |
| asym-trend | 99 tr, exp **+0.03%**, PF 1.03, payoff **1.80**, DD 20.6% | 117 tr, exp −0.03%, PF 0.98, payoff **1.88**, DD 36.5% | payoff ✅ (1.80/1.88), count borderline |
| funding-fade | 81 tr, exp −0.32%, PF 0.66, payoff 0.41, DD 32.1% | 55 tr, exp −0.16%, PF 0.85, payoff 0.45, DD 22.3% | count ❌, payoff ❌ |

`asym-trend` is the first candidate in the project to hit the payoff target (1.80/1.88 vs the
≥1.5 design goal and ≥0.8 gate floor) with expectancy roughly flat. Its weakness is profit
factor (~1.03, gate needs 1.3) and drawdown (20.6% BTC, 36.5% ETH). Phase 4b will say exactly
which criterion kills it and by how much.

## Measured constraints that shape what comes next

1. **Costs are first-order.** 17.0 bps round trip including impact + funding. Strategies must
   clear that per trade.
2. **Payoff is achievable; profit factor is the wall.** Two cohort-1 candidates and `asym-trend`
   now clear payoff ≥ 0.8. None clear PF ≥ 1.3.
3. **Drawdown consistency is the second wall.** Chained OOS drawdowns are 30–41%, against a 20%
   ceiling. Position sizing is currently fixed-fraction; vol-targeted sizing is untested.
4. **Monthly consistency is the third wall.** Cohort-1 positive months: 22–28% against a 70%
   requirement. Profits are concentrated in a few months.
5. **Orca has restarted 5× this session**, each time destroying terminals and dropping the run
   binding. No work lost — every lane writes to disk incrementally. The coordinator binding is
   the fragile part, not the workers.

## Open items carried forward

- GATE-3 is resolved FAIL (`gate_7e33a3a2a41a`). Phase 5 stays blocked until a candidate passes
  every §A–D criterion on out-of-sample data. No candidate is close enough to wave through.
- The next design iteration should target **gross edge per trade**, not win rate: at 17 bps
  round-trip, a candidate needs > 17 bps of gross edge just to break even, and roughly
  30–35 bps/trade to reach PF 1.3 at a ~36% win rate.
- A maker/limit execution path needs a **fill model** before it can be used legitimately — §D
  prohibits claiming a win rate from unfilled exits. ADR-001 already records the 2.0 bps maker
  fee for exactly this purpose.
- Bybit **testnet** endpoints and API-key/trading scopes remain `HYPOTHESIS`; must be
  established before GATE-5 (live). Never probed.
- `reproduce` fails on a leading gap under default `gap_policy=reject` (correct but surprising).
- Tampered Parquet rejects with a raw DuckDB `InvalidInputException`, not a package `StoreError`.
- Orca restarted 5× during the previous session, each time destroying terminals and dropping the
  run binding. All work survived on disk; the coordinator binding is the fragile part. After the
  2026-11-10 restart, `task_4354950bc655` also regressed from `completed` to `ready` — app-held
  status is not durable evidence; the disk artifacts are.
- `pytest tests` fails collection with an `import file mismatch`: `tests/data/test_lookahead.py`
  and `tests/strategy/test_lookahead.py` share a basename and neither directory is a package.
  Run the suites separately (`tests/data`, `tests/strategy`, `tests/backtest`), as documented, or
  fix by adding `__init__.py` files / renaming. Current: 70 + 45 + 13 = **128 passed**.
- **GATE-3′ is resolved FAIL.** `engine/` stays empty by design. Do not dispatch D2/D3 without a
  new pre-registration. The pre-registered answer is "stop", and it is being honoured.
- The literal carry result depends on two choices that were fixed before the run and are now
  measured blockers: isolated 3× perp margin, and the level-based 3σ detector. A v2 pre-registration
  would have to re-specify (a) portfolio/cross margin or lower perp leverage, and (b) a change-based
  one-sided widening detector with a re-entry cooldown — and would have to keep static carry as a
  named policy, since it is the only economically viable one (11.06% APY, 0.30% DD).
- Cross-exchange basis remains out of scope until a new provenance gate re-admits Binance and a
  Hyperliquid connector exists.
