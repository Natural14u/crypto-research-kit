#!/usr/bin/env bash
# Read-only cockpit verifier. Creates no files, changes no Orca state, makes no network calls.
# Usage: bash scripts/verify-cockpit.sh
set -u

REPO_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd) || exit 1
AUTOSTART=/home/natural/.config/autostart/orca-ide.desktop
ORCA_CLI=/home/natural/.local/bin/orca-ide
failures=0

pass() { printf '[PASS] %s\n' "$1"; }
fail() {
  printf '[FAIL] %s\n' "$1"
  failures=$((failures + 1))
}

printf 'Step 1: autostart desktop entry\n'
if [ ! -f "$AUTOSTART" ]; then
  fail "Step 1: $AUTOSTART does not exist"
else
  found=0
  bad=0
  while IFS= read -r line; do
    found=1
    if [[ ! "$line" =~ ^Exec=/opt/Orca/orca-ide([[:space:]]|$) ]]; then
      bad=1
    fi
  done < <(grep '^Exec=' "$AUTOSTART" || true)
  if [ "$found" -eq 1 ] && [ "$bad" -eq 0 ]; then
    pass "Step 1: $AUTOSTART exists and Exec= targets /opt/Orca/orca-ide"
  else
    fail "Step 1: $AUTOSTART has no valid Exec=/opt/Orca/orca-ide line"
  fi
fi

printf 'Step 2: Orca status (read-only)\n'
STATUS_JSON=$("$ORCA_CLI" status --json 2>/dev/null) || STATUS_JSON=''
PY_STATUS='import json, sys
try:
    doc = json.load(sys.stdin)
except Exception as exc:
    print("status JSON parse failed: %s" % exc)
    sys.exit(1)
if isinstance(doc, dict) and isinstance(doc.get("result"), dict):
    doc = doc["result"]
app = doc.get("app") if isinstance(doc, dict) else None
rt = doc.get("runtime") if isinstance(doc, dict) else None
ok_app = isinstance(app, dict) and app.get("running") is True
ok_rt = isinstance(rt, dict) and rt.get("reachable") is True
print("app.running=%s runtime.reachable=%s" % (ok_app, ok_rt))
sys.exit(0 if ok_app and ok_rt else 1)
'
if [ -z "$STATUS_JSON" ]; then
  fail "Step 2: $ORCA_CLI status --json returned no output"
else
  STATUS_DETAIL=$(printf '%s\n' "$STATUS_JSON" | python3 -c "$PY_STATUS" 2>&1)
  if [ $? -eq 0 ]; then
    pass "Step 2: $ORCA_CLI status --json ($STATUS_DETAIL)"
  else
    fail "Step 2: status check failed ($STATUS_DETAIL)"
  fi
fi

printf 'Step 3: relative Markdown links\n'
LINK_DETAIL=$(python3 - "$REPO_ROOT" <<'PY'
import re
import sys
from pathlib import Path
from urllib.parse import unquote

root = Path(sys.argv[1])
sources = (("docs/agent-cockpit", True), ("templates/orca", False), ("templates/hermes", False))
files = []
for rel, recursive in sources:
    base = root / rel
    if not base.is_dir():
        print("no %s directory yet (0 links)" % rel, end="; ")
        continue
    candidates = base.rglob("*.md") if recursive else base.glob("*.md")
    files.extend(p for p in candidates if p.is_file())
files.sort()

inline = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
definition = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^>\s]+)>?(?:\s+\"[^\"]*\")?\s*$", re.M)
reference = re.compile(r"!?\[([^\]]*)\]\[([^\]]*)\]")
fence = re.compile(r"(?ms)^```.*?^```[ \t]*$")
codespan = re.compile(r"`[^`\n]*`")
scheme = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]:")

checked = 0
skipped = 0
broken = []

def external(target):
    if not target or target.startswith("#"):
        return True
    low = target.lower()
    return low.startswith(("http://", "https://", "mailto:")) or bool(scheme.match(target))

for path in files:
    text = path.read_text(encoding="utf-8", errors="replace")
    text = fence.sub("", text)
    text = codespan.sub("", text)
    defs = {m.group(1).lower(): m.group(2) for m in definition.finditer(text)}
    targets = [m.group(1) for m in inline.finditer(text)]
    targets.extend(defs.values())
    for m in reference.finditer(text):
        key = (m.group(2) or m.group(1)).lower()
        if key in defs:
            targets.append(defs[key])
    for target in targets:
        clean = target.strip().strip("<>").split("#", 1)[0].split("?", 1)[0]
        if external(clean):
            skipped += 1
            continue
        checked += 1
        resolved = (path.parent / unquote(clean)).resolve()
        if not resolved.exists():
            try:
                shown = path.relative_to(root)
            except ValueError:
                shown = path
            broken.append("%s -> %s" % (shown, target))

print("%d file(s), %d relative link(s), %d external/anchor link(s) skipped" % (len(files), checked, skipped), end="")
if broken:
    print("; broken: " + " | ".join(broken), end="")
    sys.exit(1)
sys.exit(0)
PY
)
LINK_RC=$?
if [ "$LINK_RC" -eq 0 ]; then
  pass "Step 3: $LINK_DETAIL"
else
  fail "Step 3: $LINK_DETAIL"
fi

printf 'Step 4: tracked/staged Parquet files\n'
TRACKED=$(git -C "$REPO_ROOT" ls-files -- ':(icase)*.parquet' 2>/dev/null) || TRACKED=''
STAGED=$(git -C "$REPO_ROOT" diff --cached --name-only -- ':(icase)*.parquet' 2>/dev/null) || STAGED=''
if [ -z "$TRACKED" ] && [ -z "$STAGED" ]; then
  pass "Step 4: no Parquet file is tracked or staged"
else
  fail "Step 4: tracked=[$TRACKED] staged=[$STAGED]"
fi

if [ "$failures" -eq 0 ]; then
  printf 'RESULT: PASS (4/4 steps)\n'
  exit 0
fi
printf 'RESULT: FAIL (%d step(s) failed)\n' "$failures"
exit 1
