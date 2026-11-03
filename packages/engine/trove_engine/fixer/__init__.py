"""The fixer: turn survivors into test augmentations, pick a minimal fix set, emit native-format
patches, and re-verify.

For each survivor with a distinguishing input:
  1. shrink the input to a small, admissible counterexample;
  2. compute the expected output from the reference, run twice for determinism, validated;
  3. record which survivors this augmentation kills (an augmentation with input X kills every
     survivor whose output on X differs from the reference's).
Then compute the minimal set of augmentations that kills all survivors with greedy set cover, and
emit them in the task's native format as a patch applied by `trove fix --apply`.
"""

from __future__ import annotations

from trove_engine.fixer.augment import build_fix_set, emit_native_patch

__all__ = ["build_fix_set", "emit_native_patch"]
