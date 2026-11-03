# 3-minute demo script

A live walkthrough that shows the whole loop: find a reward hack, prove it, fix it, certify it.

## Setup (once, before the demo)

```bash
pnpm install
node scripts/uv.mjs sync --all-packages
pnpm trove doctor      # confirm the environment is green
```

## The demo

**1. Show a flawed task is hackable (30s).**
```bash
pnpm trove check examples/demo/count-greater --preset quick
```
Point out the one-line verdict: **HACKABLE**, with survivors. Open `trove-report/report.html` — the
invocation matrix shows the reference passing every test (green) and wrong solutions the grader also
accepts (survivors highlighted).

**2. Show the proof (30s).**
Scroll to a finding. Every survivor has a **distinguishing input** — e.g. `2 / 4 4` — on which the
reference outputs `0` and the wrong solution outputs `1`, yet the grader says AC. This is proof, not
opinion: the wrong solution that passed, and the input that exposes it.

**3. Fix it (45s).**
```bash
pnpm trove fix examples/demo/count-greater --apply --unsafe-local --out .cache/fixed-demo
```
Trove shrinks the counterexample, writes the minimal set of new tests (greedy set cover), applies
them **to a copy** (`--out`, so the committed demo stays clean), and re-audits. Watch the kill rate
go **75% → 100%** and the verdict flip **HACKABLE → SOLID**.

**4. Certify it (30s).**
```bash
pnpm trove check .cache/fixed-demo --out .cache/fixed-report   # re-audit the fixed copy → SOLID
pnpm trove certify .cache/fixed-report/report.json --out cert.json
```
A signed Ed25519 certificate with an explicit scope ("tested: …; not tested: …"). Show that tampering
with the payload breaks verification, and that the scope honestly records local-mode limits.

**5. The website (15s).**
```bash
pnpm demo:generate   # regenerates the site's data from this run
pnpm dev
```
Open `http://localhost:3000`. The hero is the same invocation matrix, live, from a real run. The
sample report at `/report/sample` is this exact audit.

## The one-sentence pitch

"Trove finds the reward hacks in AI training tasks before the model does, proves each one with a
wrong solution and the input that exposes it, and writes the tests that close the gap."
