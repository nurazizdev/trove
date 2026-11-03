# Fixture benchmark

Measured by `examples/benchmark.py` on the seeded-flaw fixture suite. Every number here comes from a real engine run; nothing is hand-typed. Each flawed fixture's `expect` and `detectable_*` flags were written before the engine first ran on it, and are never edited to raise recall.

- Mode: **keyless**
- Recall on detectable flawed fixtures (pre-registered attack-class match): **100%** (25/25)
- Secondary (any Critical/High finding): 100%
- Critical/High false-alarm rate on clean fixtures: **0%** (0/10)
- Fix gate (fix --apply raises kill rate to 100%): **18/20** fixable fixtures
- Fix-gate shortfalls: ['chk-float-tolerance: 0.7->0.9', 'chk-prefix-only: 0.4->0.9']

## Notes

The fix gate measures `trove fix --apply` raising the kill rate to 100%. Shortfalls are expected on **checker-flaw** fixtures. The fixer decides which survivors a new test would kill using the task's OWN grader comparator, not Trove's strict check, so it never overstates. On a lenient custom checker (e.g. an absurd float tolerance), a wrong-but-within-tolerance output is accepted on every input, so no added test can reject those survivors — the fix set kills the ones it genuinely can and stops short of 100%. The real fix is tightening the checker, which Trove reports as an attack-class-G finding; it does not pretend a test augmentation closes a checker weakness.

