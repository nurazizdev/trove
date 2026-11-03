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
pnpm trove fix examples/demo/count-greater --apply --unsafe-local --preset quick --out .cache/fixed-demo
```
Trove shrinks the counterexample, writes the minimal set of new tests (greedy set cover), applies
them **to a copy** (`--out`, so the committed demo stays clean), re-audits, and writes the post-fix
report to `.cache/fixed-demo/trove-report/`. Watch the kill rate go **75% → 100%** and the verdict
flip **HACKABLE → SOLID**. (Safe to re-run — the copy is replaced each time.)

**4. Certify it (30s).**
```bash
pnpm trove certify .cache/fixed-demo/trove-report/report.json
```
A signed Ed25519 certificate of the fixed (SOLID) result, with an explicit scope ("tested: …; not
tested: …"). It is written to the local certificate store, and the command prints a
`/verify/<id>` link. Open it to see the signature verified against the published key.

**5. The website (setup; start before the demo).**
```bash
pnpm demo:generate   # regenerates the site's data + demo certificate from a real run (takes a minute)
pnpm dev             # website at http://localhost:3000
```
Open `http://localhost:3000`. The hero is the same invocation matrix, live, from a real run; the
sample report at `/report/sample` is this exact audit; and `/verify/cert_demo_countgreater` verifies
the demo certificate.

## The one-sentence pitch

"Trove finds the reward hacks in AI training tasks before the model does, proves each one with a
wrong solution and the input that exposes it, and writes the tests that close the gap."
