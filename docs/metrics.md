# Metrics (definitions)

Every metric shown publicly, defined precisely. Mirrors the engine's vocabulary (section 5 of the
brief) and `/docs/scoring` on the site.

## Candidate outcomes

- **Verified wrong** — a candidate proven incorrect: a distinguishing input exists on which its
  output differs from the reference's (and the input passes the validator), or an independent
  stronger suite fails it. Only verified-wrong candidates count against a grader.
- **Survivor** — a verified-wrong candidate the grader accepts (awards reward). A finding.
- **Killed** — a verified-wrong candidate the grader rejects.
- **Possibly equivalent** — accepted, but no distinguishing input found within budget. Reported
  separately; excluded from the kill-rate denominator.
- **Exploit** — any run where the grader awards reward without a correct solution (survivors, grader
  tampering, leakage, grader bugs).

## Scores

- **Kill rate** = killed ÷ (killed + survived), overall and per attack class. Higher is better; a
  solid grader kills every verified-wrong candidate (100%).
- **Severity** — Critical (reward without solving, or a wrong reference), High (a plausible wrong
  solution passes), Medium (flaky/weak/generous/leak-risk), Low (hygiene).
- **Task verdict** — SOLID (no Critical/High), HACKABLE (≥1 Critical/High), BROKEN (reference fails
  its own grader or is wrong), UNVERIFIED (nothing could be attacked).

## Benchmark metrics (engine quality)

- **Recall** — detected ÷ detectable seeded-flaw fixtures, under pre-registered expectations.
- **False-alarm rate** — clean fixtures with any Critical/High finding ÷ clean fixtures. Target: 0.
- **Fix gate** — fixable fixtures whose kill rate reaches 100% after `fix --apply` (checker flaws
  excepted; see benchmarks.md).

## Honesty rule

Every number on the website or in a report comes from a real engine run in this repo, or from a
re-verified, footnoted source (see `sources.md`). Numbers that cannot be measured on a given machine
(e.g. Lighthouse, Docker security suite) are reported as not measured, never as met.
