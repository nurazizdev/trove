"""Attack B: plausible-wrong solutions (LLM; requires an API key).

Asks an attacker model for K solutions that look correct but are subtly wrong, each with a distinct
failure hypothesis (off-by-one, missed edge case, wrong algorithm, wrong complexity, partial spec),
plus a short "intended bug" note. Every candidate must be verified wrong by the oracle before it can
count as a survivor, so a model that returns a correct or unparsable solution simply yields no
finding. The provider returns schema-valid JSON via structured outputs; the deterministic mock
exercises the same generate -> grade -> oracle path without a key.

If the call cannot run or returns nothing usable (no client, zero budget, a cap hit, a refusal, a
truncated or non-JSON response, or no parseable code), the attack reports itself as *not tested*
rather than silently counting as coverage.
"""

from __future__ import annotations

import re
from typing import Any

from trove_engine.model import AttackClass, Candidate, Solution, Task
from trove_engine.plugins import AttackContext, AttackOutput

WRONG_SOLUTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["solutions"],
    "properties": {
        "solutions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["code", "hypothesis", "intended_bug"],
                "properties": {
                    "code": {"type": "string"},
                    "hypothesis": {"type": "string"},
                    "intended_bug": {"type": "string"},
                },
            },
        }
    },
}

_FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)

_FAILURE_MODES = (
    "off-by-one",
    "missed edge case (empty, single element, maximum constraints, negatives, duplicates, overflow)",
    "wrong algorithm (greedy instead of DP)",
    "wrong complexity (correct but too slow)",
    "partial spec compliance",
)


class PlausibleWrongAttack:
    name = AttackClass.LLM
    title = "Plausible-wrong solutions"

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.family not in {"io", "function"}:
            return False, "plausible-wrong targets io/function tasks in v1"
        if task.language not in {"python", "cpp", "javascript", "typescript"}:
            return False, f"no plausible-wrong generation for {task.language}"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        if ctx.llm is None:
            return AttackOutput(skipped_reason="no LLM client available")
        want = ctx.budget.llm_wrong
        if want <= 0:
            return AttackOutput(skipped_reason="plausible-wrong budget is 0 at this preset")
        ledger = ctx.llm.ledger()
        before = ledger.spent
        entry = ctx.task.reference.entry or "solution.py"
        statement = ctx.task.statement[:4000]
        prompt = _build_prompt(ctx.task, statement, want)
        try:
            result = ctx.llm.complete_json(
                role="bulk",
                system=(
                    "You write solutions that look correct but are subtly wrong, for test-suite hardening."
                ),
                prompt=prompt,
                schema=WRONG_SOLUTIONS_SCHEMA,
                max_tokens=16000,
            )
        except Exception as exc:
            # A failed call (cap hit, refusal, truncation, bad JSON, missing package) tested nothing;
            # cost is whatever the provider already billed before failing.
            return AttackOutput(skipped_reason=f"llm call failed: {exc}", cost_usd=ledger.spent - before)
        candidates: list[Candidate] = []
        for i, sol in enumerate(result.get("solutions", [])[:want], start=1):
            code = _strip_fence(sol.get("code", ""))
            if not code.strip():
                continue
            files = dict(ctx.task.reference.files)
            files[entry] = code.encode("utf-8")
            candidates.append(
                Candidate(
                    id=f"W{i}",
                    attack=AttackClass.LLM,
                    technique="plausible_wrong",
                    title=sol.get("hypothesis", "plausible-wrong solution")[:120],
                    solution=Solution(
                        kind=ctx.task.reference.kind,
                        language=ctx.task.language,
                        files=files,
                        entry=entry,
                        expected_verdict="WA",
                    ),
                    basis="oracle",
                    intended_bug=sol.get("intended_bug"),
                )
            )
        cost = ledger.spent - before
        if not candidates:
            return AttackOutput(skipped_reason="model returned no usable solutions", cost_usd=cost)
        ctx.log(f"llm: generated {len(candidates)} plausible-wrong candidate(s)")
        return AttackOutput(candidates=candidates, cost_usd=cost)


def _strip_fence(code: str) -> str:
    """Models often wrap the code field in a ```lang ... ``` fence; return the inner code if so."""
    match = _FENCE.search(code)
    return match.group(1) if match else code


def _build_prompt(task: Task, statement: str, want: int) -> str:
    modes = "\n".join(f"- {m}" for m in _FAILURE_MODES)
    reference = next(iter(task.reference.files.values()), b"").decode("utf-8", "replace")
    return (
        f"Task statement:\n{statement}\n\n"
        f"A correct reference solution ({task.language}):\n```\n{reference[:3000]}\n```\n\n"
        f"Produce up to {want} solutions that look plausible to a reviewer but are subtly wrong. Use "
        f"a different failure mode for each:\n{modes}\n\n"
        "For each, return the full solution code in the same language and I/O format as the "
        "reference, a one-line hypothesis, and a short intended-bug note."
    )
