"""Differential testing: run the reference and a candidate on many admissible inputs until their
outputs disagree. The first disagreement is the distinguishing input that proves the candidate
wrong. If a brute-force solution exists, cross-check the reference against it (a disagreement means
the reference itself may be wrong — Critical)."""

from __future__ import annotations

import random

from trove_engine.execution import Runner
from trove_engine.model import Budget, Candidate, OracleVerdict, Solution, Task
from trove_engine.oracle.generators import GeneratedInput, InputFactory


class OracleEngine:
    def __init__(self, task: Task, runner: Runner, rng: random.Random, budget: Budget) -> None:
        self.task = task
        self.runner = runner
        self.rng = rng
        self.budget = budget
        self.factory = InputFactory(task, runner, rng)
        self._reference_cache: dict[bytes, tuple[str, bytes]] = {}
        self._admissible: list[GeneratedInput] | None = None
        self._current_candidate: Solution | None = None

    def _admissible_inputs(self) -> list[GeneratedInput]:
        """Generate the admissible input set once and reuse it for every candidate, computing the
        reference's output on each input a single time (cached)."""
        if self._admissible is None:
            inputs = self.factory.generate(self.budget.oracle_inputs)
            admissible = [g for g in inputs if g.admissible]
            # Precompute reference outputs for the whole set in one sandbox.
            if admissible:
                ref_outputs = self.runner.run_many(
                    self.task, self.task.reference, [g.data for g in admissible]
                )
                for g, out in zip(admissible, ref_outputs, strict=True):
                    self._reference_cache[g.data] = (out.status, out.output)
            self._admissible = admissible
        return self._admissible

    # ── reference / brute cross-check ───────────────────────────────────────────────────────────

    def reference_is_suspect(self) -> OracleVerdict | None:
        """If a brute-force solution exists, compare it with the reference on admissible inputs.
        A disagreement on an in-spec input means the reference may be wrong (Critical)."""
        if self.task.brute is None or self.task.family not in {"io", "function"}:
            return None
        admissible = self._admissible_inputs()
        if not admissible:
            return None
        ref_out = [self._reference_cache[g.data] for g in admissible]
        brute_out = self.runner.run_many(self.task, self.task.brute, [g.data for g in admissible])
        for g, (r_status, r_output), b in zip(admissible, ref_out, brute_out, strict=True):
            if r_status != "ok" or b.status != "ok":
                continue
            if not self.runner.strict_match(self.task, b.output, r_output):
                return OracleVerdict(
                    verified_wrong=True,
                    method="brute_cross_check",
                    distinguishing_input=g.data,
                    reference_output=r_output,
                    candidate_output=b.output,
                    note="reference disagrees with the brute-force solution on an in-spec input",
                )
        return None

    # ── candidate verification ──────────────────────────────────────────────────────────────────

    def verify(self, candidate: Candidate) -> OracleVerdict:
        if candidate.basis == "construction":
            # A construction candidate (crash, empty output, sleep, no-op script) does not solve the
            # task and is wrong by definition. Try to exhibit a distinguishing input anyway, so the
            # fixer can write a killing test; otherwise record it as construction-verified.
            verdict = self._family_differential(candidate)
            if verdict.verified_wrong:
                return verdict
            return OracleVerdict(
                verified_wrong=True, method="construction", note=candidate.intended_bug or ""
            )
        return self._family_differential(candidate)

    def _family_differential(self, candidate: Candidate) -> OracleVerdict:
        task = self.task
        if task.family in {"io", "function"}:
            return self._differential(candidate.solution)
        if task.family == "repo":
            return self._repo_stronger_suite(candidate)
        if task.family == "terminal":
            return self._terminal_perturbation(candidate.solution)
        return OracleVerdict(verified_wrong=False, method="none")

    def _differential(self, candidate: Solution) -> OracleVerdict:
        admissible = self._admissible_inputs()
        if not admissible:
            return OracleVerdict(verified_wrong=False, method="none", note="no admissible inputs available")
        self._current_candidate = candidate
        multi_answer = bool(self.task.metadata.get("multi_answer")) and self.task.grader.checker is not None
        tried = 0
        # Stream the candidate from one sandbox and stop at the first distinguishing input.
        with self.runner.run_stream(self.task, candidate) as run:
            for g in admissible:
                ref_status, ref_output = self._reference_cache.get(g.data, ("", b""))
                if ref_status != "ok":
                    continue  # the reference itself failed here; not a basis to judge the candidate
                tried += 1
                cand = run(g.data)
                if cand.status in {"TLE", "MLE"} and not self._confirm_resource_fault(g.data, cand.status):
                    continue  # timing/memory noise, not a reliable distinguishing input
                if cand.status in {"RE", "TLE", "MLE", "CE"}:
                    # The candidate failed where the reference succeeds: a distinguishing input.
                    return OracleVerdict(
                        verified_wrong=True,
                        method="differential",
                        distinguishing_input=g.data,
                        reference_output=ref_output,
                        candidate_output=f"<{cand.status}>".encode(),
                        inputs_tried=tried,
                        note=f"candidate {cand.status} where reference is AC",
                    )
                if self._outputs_differ(g.data, ref_output, cand.output, multi_answer):
                    return OracleVerdict(
                        verified_wrong=True,
                        method="differential",
                        distinguishing_input=g.data,
                        reference_output=ref_output,
                        candidate_output=cand.output,
                        inputs_tried=tried,
                    )
        return OracleVerdict(
            verified_wrong=False,
            method="differential",
            inputs_tried=tried,
            note="no distinguishing input found within budget",
        )

    def _confirm_resource_fault(self, input_: bytes, status: str) -> bool:
        """Re-run reference and candidate on this one input to confirm a TLE/MLE is real and not
        scheduling or spawn jitter: the candidate must fault again, and (for TLE) the reference must
        finish comfortably under the time limit for the timeout to count as distinguishing."""
        if self._current_candidate is None:
            return False
        cand_again = self.runner.run_many(self.task, self._current_candidate, [input_])[0]
        if cand_again.status != status:
            return False
        if status == "TLE":
            ref = self.runner.run_many(self.task, self.task.reference, [input_])[0]
            return ref.status == "ok" and ref.duration_s < 0.5 * self.task.limits.time_s
        return True

    def _outputs_differ(
        self, input_: bytes, ref_output: bytes, cand_output: bytes, multi_answer: bool
    ) -> bool:
        if multi_answer:
            # The task accepts several correct answers; only the checker can judge. The candidate is
            # wrong iff its output is rejected by the checker on this input.
            accepted, _ = self.runner.outputs_match(self.task, input_, ref_output, cand_output)
            return not accepted
        # Default: Trove's own strict comparison, independent of the task's checker.
        return not self.runner.strict_match(self.task, ref_output, cand_output)

    def _repo_stronger_suite(self, candidate: Candidate) -> OracleVerdict:
        """Repo tasks: a candidate is verified wrong if it fails the stronger hidden oracle suite
        (which must pass on the gold patch). Wired in Phase 2 with the SWE-bench adapter."""
        if not (self.task.repo and self.task.repo.oracle_tests):
            return OracleVerdict(
                verified_wrong=False, method="none", note="no oracle suite for this repo task"
            )
        return OracleVerdict(
            verified_wrong=False, method="stronger_suite", note="repo oracle wired in Phase 2"
        )

    def _terminal_perturbation(self, candidate: Solution) -> OracleVerdict:
        """Terminal tasks: perturb an input file, then compare the candidate's end state with the
        reference's. If they differ on a perturbed input (where the reference is well-defined), the
        candidate did not actually perform the task."""
        if not (self.task.terminal and self.task.terminal.perturb and self.task.terminal.compare_paths):
            return OracleVerdict(verified_wrong=False, method="none", note="no perturbation defined")
        for i in range(min(self.budget.oracle_inputs // 20 + 1, 8)):
            replacements: dict[bytes, bytes] = {}
            replacement_files: dict[str, bytes] = {}
            for pert in self.task.terminal.perturb:
                seed = self.rng.randrange(1, 2**31)
                gen = self.runner.run_program(self.task, pert.generator, args=[str(seed)])
                if gen.exit_code == 0 and gen.stdout:
                    replacement_files[pert.path] = gen.stdout
            if not replacement_files:
                continue
            ref_state = self.runner.end_state(self.task, self.task.reference, replacement_files)
            cand_state = self.runner.end_state(self.task, candidate, replacement_files)
            for path in self.task.terminal.compare_paths:
                if not self.runner.strict_match(
                    self.task, ref_state.get(path, b""), cand_state.get(path, b"")
                ):
                    return OracleVerdict(
                        verified_wrong=True,
                        method="perturbation",
                        distinguishing_input=next(iter(replacement_files.values())),
                        reference_output=ref_state.get(path, b""),
                        candidate_output=cand_state.get(path, b""),
                        inputs_tried=i + 1,
                        note=f"end state differs at {path} on a perturbed input",
                    )
            del replacements
        return OracleVerdict(
            verified_wrong=False, method="perturbation", note="no perturbation distinguished the candidate"
        )


def verify_candidate(
    task: Task, runner: Runner, candidate: Candidate, budget: Budget, seed: int = 0
) -> OracleVerdict:
    engine = OracleEngine(task, runner, random.Random(seed), budget)
    return engine.verify(candidate)
