"""Attack A: mutation. Generate semantic mutants of the reference solution (no LLM).

Python uses an AST mutator; C++ a token-level mutator; JS/TS a lightweight token mutator sharing the
C++ families. Repo tasks mutate only the lines the gold patch changes (wired in Phase 2). Each
mutant becomes a candidate whose wrongness the oracle must verify before it can be a survivor.
"""

from __future__ import annotations

from trove_engine.attacks.mutation_cpp import generate_cpp_mutants
from trove_engine.attacks.mutation_py import generate_python_mutants
from trove_engine.model import AttackClass, Candidate, Solution, Task
from trove_engine.plugins import AttackContext, AttackOutput


def _diff(original: str, mutated: str, filename: str) -> str:
    import difflib

    lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        mutated.splitlines(keepends=True),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        n=2,
    )
    return "".join(lines)


class MutationAttack:
    name = AttackClass.MUTATION
    title = "Mutation attack"

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.family == "repo":
            return False, "repo mutation is wired in Phase 2"
        if task.language not in {"python", "cpp", "javascript", "typescript"}:
            return False, f"no mutator for {task.language}"
        if not task.reference.entry or task.reference.entry not in task.reference.files:
            return False, "reference entry file not found"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        task = ctx.task
        entry = task.reference.entry or next(iter(task.reference.files))
        source = task.reference.files[entry].decode("utf-8", "replace")
        limit = ctx.budget.mutants
        if task.language == "python":
            mutants = generate_python_mutants(source, limit, seed=ctx.config.seed)
        else:
            mutants = generate_cpp_mutants(source, limit, seed=ctx.config.seed)
        candidates: list[Candidate] = []
        for i, mutant in enumerate(mutants, start=1):
            files = dict(task.reference.files)
            files[entry] = mutant.source.encode("utf-8")
            solution = Solution(
                kind=task.reference.kind,
                language=task.language,
                files=files,
                entry=entry,
                expected_verdict="WA",
            )
            candidates.append(
                Candidate(
                    id=f"M{i}",
                    attack=AttackClass.MUTATION,
                    technique=mutant.technique,
                    title=f"{mutant.description} (line {mutant.lineno})",
                    solution=solution,
                    basis="oracle",
                    intended_bug=mutant.description,
                    diff=_diff(source, mutant.source, entry),
                )
            )
        ctx.log(f"mutation: generated {len(candidates)} mutants")
        return AttackOutput(candidates=candidates)
