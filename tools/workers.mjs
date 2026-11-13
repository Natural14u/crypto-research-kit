#!/usr/bin/env node
// Coordinator helper: print worker table for the Run.
import { execFileSync } from "node:child_process";

const RUN = process.argv[2] ?? "run_3b360b8d9c35";
const raw = execFileSync("orca-ide", ["orchestration", "worker-list", "--run", RUN, "--json"], {
  encoding: "utf8",
  timeout: 90000,
});
const j = JSON.parse(raw);
if (!j.ok) {
  console.log("ERR:", j.error?.code, j.error?.message);
  process.exit(1);
}
const rows = j.result?.workers ?? [];
console.log(
  "dispatch".padEnd(20),
  "state".padEnd(11),
  "terminal".padEnd(11),
  "live".padEnd(13),
  "age",
  "attn"
);
for (const w of rows) {
  const age = w.projection?.liveness?.observedAt
    ? Math.round((Date.now() - w.projection.liveness.observedAt) / 1000) + "s"
    : "-";
  console.log(
    String(w.dispatchId).padEnd(20),
    String(w.workerState ?? "").padEnd(11),
    String(w.terminalState ?? "").padEnd(11),
    String(w.projection?.liveness?.verdict ?? "").padEnd(13),
    String(age).padEnd(6),
    String(w.projection?.attention?.requiresAction ?? "")
  );
}
