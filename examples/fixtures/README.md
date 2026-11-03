# Seeded-flaw fixture suite

The engine's own benchmark. Every folder under `flawed/` is a task with one or more deliberately seeded grader flaws (numbered as in section 13.1 of `docs/BUILD_BRIEF.md`); every folder under `clean/` is a well-tested task on which Trove must raise **no Critical or High finding**.

Run it:

```bash
node scripts/uv.mjs run python examples/benchmark.py --quick
```

## Manifest: `fixture.yaml`

Each fixture folder holds a normal native task (`task.yaml` and friends) plus `fixture.yaml`, which the engine ignores (it is excluded from the content hash) and the benchmark reads:

```yaml
kind: flawed               # flawed | clean
flaws: [2, 24]             # flaw numbers from the brief's list of 30
intent: >                  # what is wrong with the grader, in one or two sentences
  Tests never include an empty list; a mutant that drops the empty-input branch passes.
expect:                    # detection = at least one finding matching any entry
  - attack: mutation       # attack class expected to find it
    min_severity: high     # lowest severity that counts
    technique: null        # optional exact technique slug
detectable_keyless: true   # detectable by attacks A, C, E, F, G without an API key
detectable_full: true      # detectable with every attack (mock or real LLM)
fixable: true              # test augmentation can kill every survivor (fix gate)
```

**Honesty rule:** `detectable_keyless`, `detectable_full`, `expect` and `fixable` are written when the fixture is created, before the engine first runs on it, and are never edited afterwards to raise the measured recall. If a fixture turns out to be mis-specified, fix the fixture itself (and say so in the commit message), not the expectation.

Clean fixtures use `kind: clean` and `expect: []`.
