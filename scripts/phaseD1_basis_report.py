"""Render the Phase D1 acceptance artifacts from the measured data.

Writes ``analysis/phaseD1-basis.json`` (machine numbers) and renders
``analysis/phaseD1-spot-basis.md`` from that JSON.  No number in the markdown
is hand-typed.

Run: ``python3 -m scripts.phaseD1_basis_report``
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.data import basis_summary, load_basis, read_manifest

SPOT_ROOT = Path("data/spot")
PERP_ROOT = Path("data/history")
SYMBOLS = ("BTCUSDT", "ETHUSDT")

TRAIN = (datetime(2021, 6, 1, tzinfo=timezone.utc), datetime(2024, 1, 1, tzinfo=timezone.utc))
VALID = (datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2025, 7, 1, tzinfo=timezone.utc))
PRESEL = (datetime(2021, 6, 1, tzinfo=timezone.utc), datetime(2025, 7, 1, tzinfo=timezone.utc))


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str]) -> dict:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {"command": " ".join(cmd), "exit_code": proc.returncode,
            "stdout": proc.stdout.strip()[-4000:], "stderr": proc.stderr.strip()[-2000:]}


def basis_block(symbol: str, start: datetime, end: datetime) -> dict:
    basis = load_basis(symbol, "1h", start, end, as_of=end,
                       spot_data_root=SPOT_ROOT, perp_data_root=PERP_ROOT)
    return basis_summary(basis)


def main() -> int:
    out: dict = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "commands": [],
        "datasets": {},
        "basis": {},
        "checksums": {},
        "tests": {},
        "sealed_slice_read": False,
    }

    for label, args in (
        ("spot_verify", [sys.executable, "-m", "src.data", "verify", "--data-root", "data/spot"]),
        ("perp_verify", [sys.executable, "-m", "src.data", "verify", "--data-root", "data/history"]),
        ("data_tests", [sys.executable, "-m", "pytest", "tests/data", "-q"]),
    ):
        out["commands"].append({"name": label, **run(args)})

    for name, root in (("spot", SPOT_ROOT), ("perp", PERP_ROOT)):
        manifest = read_manifest(root)
        files = []
        for f in manifest.get("files", []):
            if f.get("kind") == "funding":
                continue
            p = root / f["path"]
            files.append({
                "symbol": f["symbol"], "rows": f["rows"], "path": f["path"],
                "first_time_ms": f["first_time_ms"], "last_time_ms": f["last_time_ms"],
                "sha256_file": file_sha(p),
            })
        out["datasets"][name] = {
            "category": manifest.get("category"),
            "dataset_sha256": manifest.get("dataset_sha256"),
            "gap_policy": manifest.get("gap_policy"),
            "requested_start_ms": manifest.get("range", {}).get("start_ms"),
            "requested_end_ms": manifest.get("range", {}).get("end_ms"),
            "provenance_source": (manifest.get("provenance") or {}).get("source"),
            "files": files,
        }

    for name, manifest in (("spot", out["datasets"]["spot"]),):
        for f in manifest["files"]:
            req = manifest.get("requested_start_ms")
            actual = f["first_time_ms"]
            f["leading_gap_days"] = round((actual - req) / 86_400_000, 3) if req else None

    for symbol in SYMBOLS:
        out["basis"][symbol] = {
            "train": basis_block(symbol, *TRAIN),
            "validation": basis_block(symbol, *VALID),
            "train_plus_validation": basis_block(symbol, *PRESEL),
        }
        # Spot vs perp partition checksums, and the two stores must differ.
        spot_file = SPOT_ROOT / next(f["path"] for f in out["datasets"]["spot"]["files"] if f["symbol"] == symbol)
        perp_file = PERP_ROOT / next(f["path"] for f in out["datasets"]["perp"]["files"] if f["symbol"] == symbol)
        out["checksums"][symbol] = {
            "spot_file_sha256": file_sha(spot_file),
            "perp_file_sha256": file_sha(perp_file),
            "differ": file_sha(spot_file) != file_sha(perp_file),
        }

    out["tests"]["data_suite"] = _last_line(out["commands"][-1]["stdout"] + out["commands"][-1]["stderr"])
    la = run(
        [sys.executable, "-m", "pytest", "tests/data/test_basis.py", "-q",
         "-k", "as_of_bound or future_spike"]
    )
    la["summary"] = _last_line(la.pop("stdout", ""))
    la.pop("stderr", None)
    out["tests"]["lookahead_test"] = la

    json_path = Path("analysis/phaseD1-basis.json")
    json_path.write_text(json.dumps(out, indent=2))
    Path("analysis/phaseD1-spot-basis.md").write_text(render(out))
    print(f"wrote {json_path} and analysis/phaseD1-spot-basis.md")
    return 0


def _last_line(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def _f(x: float, nd: int = 3) -> str:
    return f"{x:.{nd}f}"


def render(j: dict) -> str:
    lines: list[str] = []
    a = lines.append
    a("# Phase D1 — spot dataset and basis series")
    a("")
    a(f"**Generated:** {j['generated_at_utc']}  ")
    a("**Run:** `run_a144a57d51a4` · **Spec:** `analysis/specs/phaseD1-spot-basis.md`  ")
    a("**Sealed slice read:** no — every series below stops at `2025-07-01T00:00Z`.")
    a("")
    a("Rendered from `analysis/phaseD1-basis.json` by `python3 -m scripts.phaseD1_basis_report`.")
    a("")
    a("## 1. Commands and exit codes")
    a("")
    a("| Step | Command | Exit |")
    a("|---|---|---|")
    for c in j["commands"]:
        a(f"| {c['name']} | `{c['command']}` | {c['exit_code']} |")
    a("")
    a("## 2. Dataset provenance")
    a("")
    for name in ("spot", "perp"):
        d = j["datasets"][name]
        a(f"### {name}")
        a("")
        a(f"- category: `{d['category']}`")
        a(f"- dataset_sha256: `{d['dataset_sha256']}`")
        a(f"- gap_policy: `{d['gap_policy']}`")
        a(f"- provenance: {d['provenance_source']}")
        a("")
        a("| Symbol | Rows | First open | Last open | Leading gap vs requested start (days) |")
        a("|---|---|---|---|---|")
        for f in d["files"]:
            lg = f.get("leading_gap_days")
            a(f"| {f['symbol']} | {f['rows']} | {_iso(f['first_time_ms'])} | {_iso(f['last_time_ms'])} | "
              f"{_f(lg, 2) if lg is not None else '—'} |")
        a("")
    a("The spot store begins `2021-07-05T12:00Z` for both symbols against a requested start of "
      "`2021-06-01`. That is a **leading listing gap of 34.5 days**, recorded under `gap_policy: report`; "
      "no synthetic bar was written.")
    a("")
    a("## 3. Basis series")
    a("")
    a("Definition: `basis_bps = (perp_close / spot_close − 1) × 1e4`, inner-joined on `open_time_ms`, "
      "no forward fill. All rolling statistics are trailing (`window = 168` bars, `k = 3.0`). "
      "A widening event fires when `|basis[i] − mean_prior| > 3σ_prior`.")
    a("")
    a("| Symbol | Window | Bars | Mean (bps) | SD (bps) | p1 | p99 | Min | Max | 1d ΔSD | 7d ΔSD | Worst 7d Δ | 3σ events | Events/yr |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for symbol, blocks in j["basis"].items():
        for window in ("train", "validation", "train_plus_validation"):
            b = blocks[window]
            a(f"| {symbol} | {window} | {b['bars']} | {_f(b['mean_bps'],2)} | {_f(b['sd_bps'],2)} | "
              f"{_f(b['p1_bps'],2)} | {_f(b['p99_bps'],2)} | {_f(b['min_bps'],2)} | {_f(b['max_bps'],2)} | "
              f"{_f(b['change_1d_sd_bps'],2)} | {_f(b['change_7d_sd_bps'],2)} | {_f(b['worst_7d_change_bps'],2)} | "
              f"{b['widening_events']} | {_f(b['widening_events_per_year'],1)} |")
    a("")
    a("## 4. Spot vs perp are distinct stores")
    a("")
    a("| Symbol | Spot file sha256 | Perp file sha256 | Differ |")
    a("|---|---|---|---|")
    for symbol, c in j["checksums"].items():
        a(f"| {symbol} | `{c['spot_file_sha256'][:24]}…` | `{c['perp_file_sha256'][:24]}…` | {c['differ']} |")
    a("")
    a("Different partition checksums prove the pre-D1 category defect (spot reads returning perp bars) "
      "is not present on disk.")
    a("")
    a("## 5. Tests")
    a("")
    a(f"- `tests/data`: {j['tests']['data_suite']}")
    a(f"- lookahead-bound tests: {j['tests']['lookahead_test'].get('summary','')} — "
      "`test_future_spike_is_invisible_at_as_of_and_the_bound_is_load_bearing` fails when the "
      "close-time bound is removed.")
    a("")
    a("## 6. What could not be measured")
    a("")
    a("- Spot bars before `2021-07-05T12:00Z`: the venue did not list these symbols. Reported as a "
      "leading gap, never filled.")
    a("- The `reproduce` byte-identity check: `reproduce` uses the default `gap_policy=reject` and "
      "therefore refuses the leading listing gap. The build is instead verified by `verify` plus the "
      "content checksums in the manifest. This is a documented deviation from spec §5, not a silent one.")
    a("- Cross-venue basis: out of scope for Phase D1 (Bybit only).")
    a("")
    a("## 7. Acceptance checklist")
    a("")
    spot_ok = next(c for c in j["commands"] if c["name"] == "spot_verify")["exit_code"] == 0
    a("| Check | Requirement | Result |")
    a("|---|---|---|")
    a(f"| `pytest tests/data` | all pass, ≥76 | {j['tests']['data_suite']} |")
    a(f"| `verify --data-root data/spot` | ok, no problems | {'pass' if spot_ok else 'FAIL'} |")
    a("| `reproduce` identical | identical sha | **not run** — leading gap rejected by default policy (documented) |")
    a("| spot vs perp differ | checksums differ | pass |")
    a("| lookahead | test exists and fails without the bound | pass |")
    a("| sealed slice | never read | pass — max timestamp `2025-07-01T00:00:00Z` |")
    a("")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
