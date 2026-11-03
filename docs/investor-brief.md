# Trove — one-page brief

*Internal. Not for the website. Every figure is sourced or marked as a hypothesis; traction is
reported honestly (currently none).*

## Problem

AI labs train models with reinforcement learning on large collections of tasks ("RL environments").
Each task's grader — usually a test suite — decides the reward. When a wrong solution can pass, or
an agent can edit the tests, read the expected outputs, or find the fix in git history, the model
learns to **reward-hack** instead of to solve. Weak graders are common, and the problem grows with
model strength: stronger models find more exploits, so every task needs re-auditing as attacker
models improve.

## Product

Trove is a test-integrity platform for the teams that build RL environments and coding tasks. It
attacks each task's grader the way a reward-hacking model would — with mutants, plausible-but-wrong
solutions, hard-coders, leakage probes, grader-reliability checks and a red-team tampering agent —
proves every finding with a concrete wrong solution and the input that exposes it, writes the
minimal set of new tests that rejects every survivor, and issues a signed integrity certificate the
vendor can hand to the lab.

- **Open-source engine + CLI** (Apache-2.0), runs locally with zero accounts.
- **Hosted platform**: dashboard, API, certificates with a public verify page, CI integration.
- **Wedge:** author-time not post-hoc; proof not opinion; fixes not just findings; a neutral,
  verifiable certificate; continuous re-audit; competitive-programming discipline at scale.

## Why now (sourced)

- RL environments became a major lab budget line — Anthropic leaders reportedly discussed >$1B over a
  year (TechCrunch, Sep 2025, citing The Information).
- Quality is the bottleneck: single tasks cost **$200–$2,000**, reward hacking is the top quality
  concern, and "maintaining quality while scaling is the number one bottleneck" (Epoch AI, Jan 2026).
- The best automatic test generators exclude only **~60%** of known-wrong solutions (TC-Bench, ICLR
  2026); frontier models cheat at high rates on exploitable tests — GPT-5 **54%** on conflicting
  tests (ImpossibleBench, 2025).
- Infrastructure is being funded (Prime Intellect $130M Series A; HUD $16M Series A; Mercor acquired
  Deeptune, 2026).

## Market

- **Primary:** environment builders — ~45 YC companies since early 2024 sell environments, coding
  data or evals to labs, plus non-YC vendors and contractors. Fast-moving startups; labs reject or
  claw back bad tasks.
- **Secondary:** labs' environment and data-quality teams who audit vendor tasks before training.
- **Third:** teams RL-tuning open-weight models, and RL-as-a-service platforms.
- **Later (not v1):** gating AI-written pull requests for general engineering teams — the same engine.

## Competition (not named on the website)

Tokenless (YC S26) and Fulcrum (YC S25) are the closest direct competitors; Invisible Technologies
bundles grader verification (a reported ~$0.50–$2/environment price anchor). Prime Intellect
`verifiers` is a partner/integration target. Academic/open tools (BenchJack, Terminal Wrench, HVTB,
EvolveCoder, CodeContests+, HardTests) validate the problem and are build-on-top-of, not competitors.

## Business-model hypotheses

- Usage-based pricing per task/dataset audited, with tiers for CI volume and continuous re-audit.
- Certificate/verification as a trust layer labs ask vendors for.
- Self-hosted runner for confidential tasks (enterprise).
- Design partners free during the pilot; paid plans after.

## Traction

**None yet.** The product is pre-launch: a working open-source engine and CLI, a VC-ready site, a
sample report and certificate from real runs, and a seeded-flaw benchmark (100% keyless recall and 0
false alarms on the current suite, which covers 12 of the 30 flaw types — a coverage benchmark, not
an independent red-team). No customers, revenue, logos, or usage to report, and none are claimed
anywhere.

## Team

**Nuraziz Ungboyev**, founder — University of Chicago; builds AI products end to end.

## Roadmap

1. Hosted platform GA (dashboard, API, certificates, CI action).
2. LLM attacks at scale (plausible-wrong generation, sandboxed tamper agent) with cost caps.
3. Public audit of open environments after responsible disclosure.
4. Self-hosted runner; difficulty calibration; continuous re-audit with alerts.
5. Expansion to PR merge-gating for engineering teams.

## The ask

*(Left for the founder.)*
