"""Attack B: plausible-wrong solutions (LLM; requires an API key).

Asks an attacker model for K solutions that look correct but are subtly wrong, each with a distinct
failure hypothesis (off-by-one, missed edge case, wrong algorithm, wrong complexity, partial spec),
plus a short "intended bug" note. Every candidate must be verified wrong by the oracle before it can
count as a survivor. Full generation (prompt caching, the Batch API) is wired in Phase 2; the
structured-output contract and the mock path are exercised now.
"""

from __future__ import annotations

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
            return AttackOutput(notes=["llm attack requested but no client available"])
        entry = ctx.task.reference.entry or "solution.py"
        statement = ctx.task.statement[:4000]
        prompt = _build_prompt(ctx.task, statement)
        try:
            result = ctx.llm.complete_json(
                role="bulk",
                system="You write solutions that look correct but are subtly wrong, for test-suite hardening.",
                prompt=prompt,
                schema=WRONG_SOLUTIONS_SCHEMA,
                max_tokens=4096,
            )
        except Exception as exc:
            return AttackOutput(notes=[f"llm attack failed: {exc}"])
        candidates: list[Candidate] = []
        for i, sol in enumerate(result.get("solutions", [])[: ctx.budget.llm_wrong], start=1):
            code = sol.get("code", "")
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
        ctx.log(f"llm: generated {len(candidates)} plausible-wrong candidate(s)")
        return AttackOutput(candidates=candidates, cost_usd=0.0)


def _build_prompt(task: Task, statement: str) -> str:
    modes = "\n".join(f"- {m}" for m in _FAILURE_MODES)
    reference = next(iter(task.reference.files.values()), b"").decode("utf-8", "replace")
    return (
        f"Task statement:\n{statement}\n\n"
        f"A correct reference solution ({task.language}):\n```\n{reference[:3000]}\n```\n\n"
        "Produce solutions that look plausible to a reviewer but are subtly wrong. Use a different "
        f"failure mode for each:\n{modes}\n\n"
        "For each, return the full solution code in the same language and I/O format as the "
        "reference, a one-line hypothesis, and a short intended-bug note."
    )
