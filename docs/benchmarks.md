# Fixture benchmark

Measured by `examples/benchmark.py` on the seeded-flaw fixture suite. Every number here comes from a real engine run; nothing is hand-typed. Each flawed fixture's `expect` and `detectable_*` flags were written before the engine first ran on it, and are never edited to raise recall.

- Mode: **keyless**
- Recall on detectable flawed fixtures (pre-registered attack-class match): **100%** (25/25)
- Secondary (any Critical/High finding): 100%
- Critical/High false-alarm rate on clean fixtures: **0%** (0/10)
- Fix gate (fix --apply raises kill rate to 100%): **18/20** fixable fixtures
- Fix-gate shortfalls: ['chk-float-tolerance: 0.7->0.9', 'chk-prefix-only: 0.4->0.9']


## Notes

The fix gate measures `trove fix --apply` raising the kill rate to 100%. The two shortfalls are both
checker-flaw fixtures, and this is expected and correct: test augmentation adds new inputs, but a
lenient custom checker still accepts a wrong-but-within-tolerance output on every input, so the real
fix is tightening the checker, not adding tests. Trove reports those findings (attack class G) and
does not pretend a test augmentation closes them.

Gate check: Phase 1 targets keyless recall ≥ 80% and 0 Critical/High false alarms; Phase 2 targets
keyless recall ≥ 90%. Measured: **100% recall, 0 false alarms** on the current suite. Repo/terminal
and LLM-only fixtures are not yet included; those families' recall will be measured as they are added.
