#!/usr/bin/env bash
# Self-check for crypto-research-kit.  Run from anywhere:
#   bash scripts/check.sh
# Every step prints PASS/FAIL; any failure makes the script exit non-zero.
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

tmpdir="$(mktemp -d)"
status=0

# The feasibility module rewrites its JSON artifact with a fresh timestamp.
# Snapshot and restore it so this check leaves the working tree untouched.
feasibility="analysis/gate3prime-feasibility.json"
if [ -f "$feasibility" ]; then
    cp -p "$feasibility" "$tmpdir/feasibility.bak"
fi
restore_artifact() {
    if [ -f "$tmpdir/feasibility.bak" ]; then
        cp "$tmpdir/feasibility.bak" "$feasibility"
    elif [ -f "$feasibility" ]; then
        rm -f "$feasibility"
    fi
    rm -rf "$tmpdir"
}
trap restore_artifact EXIT

run_command() {
    local label="$1"
    local log="$2"
    shift 2
    if "$@" >"$log" 2>&1; then
        printf 'PASS  %s\n' "$label"
        tail -n 1 "$log" | sed 's/^/      /'
        return 0
    fi
    local rc=$?
    printf 'FAIL  %s (exit %d)\n' "$label" "$rc"
    tail -n 20 "$log" | sed 's/^/      /'
    status=1
    return 1
}

# Only timestamp fields are masked; all other stdout bytes must match.
mask_timestamps() {
    sed -E 's/[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})?/<TIMESTAMP>/g' "$1"
}

printf '== 1/5 pytest (all suites, one invocation) ==\n'
run_command "pytest: python3 -m pytest tests -q" \
    "$tmpdir/pytest.log" python3 -m pytest tests -q

printf '== 2/5 data integrity: data/history ==\n'
run_command "verify history: python3 -m src.data verify --data-root data/history" \
    "$tmpdir/history.log" python3 -m src.data verify --data-root data/history

printf '== 3/5 data integrity: data/spot ==\n'
run_command "verify spot: python3 -m src.data verify --data-root data/spot" \
    "$tmpdir/spot.log" python3 -m src.data verify --data-root data/spot

printf '== 4/5 GATE-3%s determinism ==\n' "'"
first_rc=0
second_rc=0
python3 -m research.carry_feasibility >"$tmpdir/carry1.log" 2>&1 || first_rc=$?
python3 -m research.carry_feasibility >"$tmpdir/carry2.log" 2>&1 || second_rc=$?
mask_timestamps "$tmpdir/carry1.log" >"$tmpdir/carry1.masked"
mask_timestamps "$tmpdir/carry2.log" >"$tmpdir/carry2.masked"
if [ "$first_rc" -eq 0 ] && [ "$second_rc" -eq 0 ] &&
    cmp -s "$tmpdir/carry1.masked" "$tmpdir/carry2.masked"; then
    printf 'PASS  carry feasibility: python3 -m research.carry_feasibility (2 runs, timestamp-masked stdout identical)\n'
else
    printf 'FAIL  carry feasibility: exits %d/%d or timestamp-masked stdout differs\n' \
        "$first_rc" "$second_rc"
    diff -u "$tmpdir/carry1.masked" "$tmpdir/carry2.masked" | sed 's/^/      /'
    tail -n 20 "$tmpdir/carry2.log" | sed 's/^/      /'
    status=1
fi

printf '== 5/5 Markdown link check ==\n'
python3 <<'PY' >"$tmpdir/links.log" 2>&1
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

files = [Path("README.md"), *sorted(Path("analysis").glob("*.md")),
         *sorted(Path("docs").rglob("*.md"))]
link_re = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
errors = []
checked = skipped = 0

for source in files:
    in_fence = False
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = re.sub(r"`[^`]*`", "", line)
        for raw in link_re.findall(line):
            target = raw.strip().split()[0].strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or not parsed.path or parsed.path.startswith("#"):
                continue
            checked += 1
            local = re.sub(r":\d+(?:-\d+)?$", "", unquote(parsed.path))
            # candidates/ holds gitignored local research clones; those links
            # are evidence citations, not paths in the published repository.
            if "candidates" in Path(local).parts:
                skipped += 1
                continue
            destination = (source.parent / local).resolve()
            if not destination.exists():
                errors.append(f"{source}: {target} -> missing {destination}")

print(f"checked {len(files)} markdown files, {checked} links "
      f"({skipped} gitignored candidates/ citations skipped)")
for error in errors:
    print(error, file=sys.stderr)
sys.exit(1 if errors else 0)
PY
link_rc=$?
if [ "$link_rc" -eq 0 ]; then
    printf 'PASS  markdown links: README.md, analysis/*.md, docs/**/*.md\n'
    tail -n 1 "$tmpdir/links.log" | sed 's/^/      /'
else
    printf 'FAIL  markdown links (exit %d)\n' "$link_rc"
    tail -n 20 "$tmpdir/links.log" | sed 's/^/      /'
    status=1
fi

if [ "$status" -eq 0 ]; then
    printf 'ALL CHECKS PASSED\n'
else
    printf 'CHECKS FAILED\n'
fi
exit "$status"
