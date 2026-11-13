#!/usr/bin/env node
// Coordinator tool: assemble the Phase 0 verdict matrix from the worker reports.
// Usage: node tools/build-matrix.mjs [reportDir]
import { readdirSync, readFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const dir = process.argv[2] ?? "analysis";
const files = readdirSync(dir).filter((f) => /^phase0-.*\.md$/.test(f)).sort();

const ROLE_BY_FILE = {
  "phase0-A-live-bot-frameworks.md": "Execution engine",
  "phase0-B-backtest-research-engines.md": "Research / backtest engine",
  "phase0-C-ai-rl-decision-layers.md": "Decision layer",
  "phase0-D-exchange-connectivity.md": "Exchange connectivity",
  "phase0-E-venue-data-availability.md": "Venue data availability (empirical)",
};

const rows = [];
const missing = [];

for (const file of files) {
  const text = readFileSync(join(dir, file), "utf8");
  const role = ROLE_BY_FILE[file] ?? file;

  // Every repo named in a "| `repo` |" table cell, paired with the verdict cell.
  const tableCells = [...text.matchAll(/^\|(.+)\|$/gm)].map((m) =>
    m[1].split("|").map((c) => c.trim())
  );
  if (tableCells.length === 0) {
    missing.push({ file, reason: "no markdown table found" });
    continue;
  }

  // Find the header row that contains a "Verdict" column.
  const headerIdx = tableCells.findIndex(
    (r) => r.some((c) => /^verdict$/i.test(c)) && r.length > 3
  );
  if (headerIdx === -1) {
    missing.push({ file, reason: "no table with a Verdict column" });
    continue;
  }
  const header = tableCells[headerIdx];
  const verdictCol = header.findIndex((c) => /^verdict$/i.test(c));
  const repoCol = 0;

  for (const r of tableCells.slice(headerIdx + 1)) {
    if (r.length !== header.length) continue;
    const repo = r[repoCol].replace(/[`*]/g, "").trim();
    const verdict = r[verdictCol].replace(/[`*]/g, "").trim();
    if (!repo || repo === "---" || /^repo$/i.test(repo)) continue;
    if (!verdict) continue;
    rows.push({ role, report: file, repo, verdict });
  }
}

console.log(`# Phase 0 verdict matrix\n`);
console.log(`_Assembled from ${files.length} worker report(s) by \`tools/build-matrix.mjs\`._\n`);
console.log(`| Role | Repo | Verdict | Source report |`);
console.log(`|---|---|---|---|`);
for (const r of rows) {
  console.log(`| ${r.role} | \`${r.repo}\` | **${r.verdict}** | \`${r.report}\` |`);
}

const tallies = {};
for (const r of rows) {
  const v = r.verdict.toLowerCase();
  const key = v.includes("backbone")
    ? "backbone"
    : v.includes("reject")
      ? "reject"
      : v.includes("supporting") || v.includes("library")
        ? "supporting-library"
        : v;
  tallies[key] = (tallies[key] ?? 0) + 1;
}
console.log(`\n## Tallies\n`);
for (const [k, v] of Object.entries(tallies).sort((a, b) => b[1] - a[1])) {
  console.log(`- \`${k}\`: ${v}`);
}
if (missing.length) {
  console.log(`\n## Reports needing attention\n`);
  for (const m of missing) console.log(`- \`${m.file}\` — ${m.reason}`);
}
