# trove-integrity

The open-source engine and CLI behind **Trove**: test integrity for RL environments.

Trove attacks the grader of an AI training task the way a reward-hacking model would. It submits
provably wrong solutions (mutants of the reference, hard-coders, degenerate and exploit candidates,
and, with an API key, LLM-written plausible-wrong solutions; a red-team grader-tampering agent is
planned but not yet implemented), reports exactly which ones the grader accepts, proves each finding
with a distinguishing input, and writes the smallest set of new tests that rejects every survivor.

```bash
pip install trove-integrity    # not published yet; install from the repository for now
trove doctor
trove check examples/demo --preset quick
trove fix examples/demo/<task> --apply
```

- **Kill rate:** killed verified-wrong candidates ÷ all verified-wrong candidates.
- **Survivor:** a verified-wrong candidate that the grader accepts.
- **Verified wrong:** a distinguishing input exists (and passes the validator), or an independent
  stronger check fails the candidate. Unverified candidates are never reported as findings.

Runs fully offline without any API key: the mutation, hard-coding, leakage and reliability attacks
need no model. Licensed under Apache-2.0.
