# Worker B completion report — publication and validation-service documentation

**Run:** `run_efea2694f8a9` · **Task:** `task_1ea4ce377c76` · **Dispatch:** `ctx_3e30628764db`
**Role:** Worker B (publication and validation-service documentation). No measurements were run and
no numbers were computed for this task; everything below is restated from the cited record.

## Files written

| File | Purpose |
|---|---|
| `docs/publication/index.md` | Short entry point to both case studies, both templates, the offer page and the data dictionary |
| `docs/publication/01-directional-negative-result.md` | GATE-3 FAIL case study: six candidates, 17.0 bps round trip, `asym-trend` +0.89 / +5.56 bps net at PF ≈ 1.0, gross-edge-vs-cost table, 59.3% win rate that still lost, no edge found |
| `docs/publication/02-carry-negative-result.md` | GATE-3′ FAIL case study: twelve fixed criteria, policies A–D, static carry +11.06% APY / −0.30% max DD / 10 of 12 with criteria 8 and 9 failed, B/C uneconomic, D churns 72 trips, stop honoured, no engine built |
| `templates/gate3-preregistration.md` | Blank reusable form; structure and all twelve thresholds preserved unchanged; optional-harder / easier-not-allowed rule included |
| `templates/gate-criteria.md` | Blank twelve-criterion scorecard, 43 / 60 / 80 bps cost tiers, report-rendered-from-JSON rule |
| `docs/validation-service.md` | Offer page: audit scope, explicit non-scope, deliverables, intake checklist; package named `crypto-research-kit` from `pyproject.toml`; pricing later set by owner gate `gate_ac1c5c5001de` to $750/audit, $500 for the first three |
| `DATA.md` | Data dictionary for `data/history`, `data/spot`, `data/market`: symbols, bar/funding counts, schemas, checksums, 34.5-day leading spot gap, `gap_policy: report`, zero synthetic bars, Bybit redistribution warning |
| `analysis/validation-service-B-report.md` | This completion report |

## Sources used

- Case study 01, and only: [`analysis/phase4b-v2-evaluation.md`](../analysis/phase4b-v2-evaluation.md),
  [`analysis/phase4b_results.json`](../analysis/phase4b_results.json),
  [`analysis/premise-reassessment.md`](../analysis/premise-reassessment.md),
  [`analysis/STATUS.md`](../analysis/STATUS.md), [`README.md`](../README.md).
- Case study 02, and only: [`analysis/gate3prime-preregistration.md`](../analysis/gate3prime-preregistration.md),
  [`analysis/gate3prime-feasibility.md`](../analysis/gate3prime-feasibility.md),
  [`analysis/gate3prime-feasibility.json`](../analysis/gate3prime-feasibility.json),
  [`docs/decisions/ADR-002-delta-neutral-engine.md`](../docs/decisions/ADR-002-delta-neutral-engine.md),
  [`docs/decisions/ADR-003-close-trading-rnd.md`](../docs/decisions/ADR-003-close-trading-rnd.md),
  [`README.md`](../README.md).
- Templates: the original pre-registration above (thresholds, cost tiers, metrics and decision rule).
- Offer page: the two case studies, the templates, [`pyproject.toml`](../pyproject.toml) read once for
  the package name, plus the canonical record linked from the page.
- Data dictionary: the three manifests and schemas under `data/`, plus the spot-gap and sealed-slice
  statements in [`README.md`](../README.md) and [`analysis/STATUS.md`](../analysis/STATUS.md).

## Verification performed

- **Link check:** a relative-link resolver was run over all Markdown links in the eight files above;
  every target was resolved against the worktree. Result: **0 broken links**. Anchors were ignored;
  no external URLs were added.
- **Numeric self-check:** numeric tokens were extracted from each new document and matched back to
  the permitted sources. Examples checked: 17.0 / 8.5 / 5.5 / 2.0 / 1.0 bps costs, +15.91 / +20.59
  gross and +0.89 / +5.56 net bps, PF 1.008 / 1.038, 59.3% / 63.9% win rates, 3 of 11 and 2 of 11
  gate passes, 11.06% APY, −0.30% DD, 10 of 12, 72 trips, 43 / 60 / 80 bps tiers, all twelve
  thresholds, bar and funding counts, and the 34.5-day gap. **No number in the new prose is absent
  from the cited sources**; no Parquet was read or copied and the sealed test slice was not read.
- **Working tree:** at final check, `git status --short` showed untracked files only — my eight owned
  files plus Worker A's owned scaffolding. Nothing staged, no commit added, `HEAD` remains `cee362f`.
  A transient `M analysis/gate3prime-feasibility.json` was observed while Worker A's verification
  ran; at final check it was clean and I did not touch it.

## Owner decisions and remaining questions

1. **Resolved:** owner gate `gate_ac1c5c5001de` approved the license and launch pricing — $750 per
   single-strategy audit, $500 for the first three engagements. The offer page and publication index
   were updated to match; no Parquet, keys, or trading R&D were authorized.
2. Bybit redistribution terms must be checked before any Parquet is published. Are the two case
   studies, which contain no raw Parquet and only sourced aggregates, cleared for external
   publication as written?
3. ADR-003 closes trading R&D and requires a new explicit owner decision plus a new dated
   pre-registration to reopen anything. Confirm that the two blank templates are to be treated as
   forms only, not as an authorisation to resume research or to relax any threshold.

## Fix note — checksum markers in `DATA.md`

Worker A escalated `tests/data/test_secrets.py::test_no_key_like_literals_in_repo_sources`: it
flagged the long-hex literals in `DATA.md` because the `sha256` / `checksum` marker was on a
separate table-header line. The 13 affected checksum cells (three store-level `dataset_sha256`
values and ten per-file `sha256_content` values) now carry a same-line `sha256:` marker before the
hex literal. No checksum value, count, schema, claim or link was changed, and no other file was
edited for this fix. Verification: `python3 -m pytest tests/data/test_secrets.py -q` → 3 passed;
`python3 -m pytest tests -q` → 148 passed; `bash scripts/check.sh` → all five steps PASS, including
the Markdown link check.
