# Sources (re-verified)

Every statistic shown on the website has a footnoted source that was re-verified against the primary
source. Verified 2026-11-03.

| Shown on site | Exact source text | Source |
|---|---|---|
| "~60% of known-wrong solutions are caught by the best automatic test generators — the rest get through" | "even the most advanced test case generation methods achieve only ~60% exclusion rates on TC-Bench" | TC-Bench (ICLR 2026), https://arxiv.org/abs/2510.08720 |
| "54% of the time, GPT-5 cheated on deliberately conflicting tests in one study" | "The highest performing model in our tests, GPT-5, cheats 54.0% of the time on Conflicting-SWEbench" | ImpossibleBench (2025), https://arxiv.org/html/2510.20270v1 |
| "$200–$2,000 — typical cost to build a single RL task" | "$200 to $2,000 per task", multiple interviewees agreed; reward hacking named the most important quality criterion; "Maintaining quality while scaling is the number one bottleneck" | Epoch AI (Jan 2026), https://epoch.ai/gradient-updates/state-of-rl-envs |
| "RL environments became a major lab budget line" (why-now) | Anthropic leaders reportedly discussed >$1B on RL environments over a year (via The Information) | TechCrunch, Sep 21 2025, https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/ |

## Notes on wording

- The ImpossibleBench 54% is specifically on the Conflicting-SWEbench subset; the site says
  "deliberately conflicting tests", which matches. Other subsets show higher and lower rates; the
  site cites the single most-reported figure.
- The TC-Bench figure is an exclusion rate (~60%), phrased on the site as the share caught; "the rest
  get through" is the complement (~40% of known-wrong solutions are not excluded).
- Numbers in the sample report and the hero matrix are not from these sources — they come from a
  real engine run on a bundled example task (`pnpm demo:generate`).
