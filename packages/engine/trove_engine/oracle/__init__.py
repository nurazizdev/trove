"""The oracle: decides whether a candidate is *verified wrong*, independently of the task's grader.

Trust policy (fixed; see docs/DECISIONS.md):
- A distinguishing input proves wrongness only if it is admissible: it came from the task's
  generator, or it passed the task's validator. If the task has neither a generator nor a
  validator, inputs drawn from the task's own official tests are admissible (they are in-spec by
  construction), and so are inputs an attack supplies together with an `admissible=True` marker
  (the attack asserts they are in-spec, e.g. a mutated copy of an official test).
- Wrongness on an admissible input is decided by Trove's own strict comparator by default, so a
  loose task checker cannot hide a genuinely different answer. When the task ships a custom checker
  AND declares that multiple outputs are acceptable (`metadata.multi_answer`), the checker decides
  instead, because strict comparison would flag a correct alternative answer. Checker weaknesses
  are attack G's job, not the oracle's.

For io/function tasks this is the classic competitive-programming stress-testing loop. For repo
tasks it uses a stronger hidden suite. For terminal tasks it compares end state under perturbation.
"""

from __future__ import annotations

from trove_engine.oracle.differential import OracleEngine, verify_candidate

__all__ = ["OracleEngine", "verify_candidate"]
