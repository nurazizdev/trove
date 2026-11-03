"""The orchestrator: run one task (or many) through the full pipeline and produce a TaskResult.

Pipeline per task:
  baseline (reference vs grader, N runs for flakiness)
  -> if the reference fails its own grader: BROKEN, stop
  -> brute cross-check (reference may be wrong -> Critical)
  -> each enabled attack generates candidates (and direct findings/probes)
  -> grade every candidate with the task's own grader
  -> oracle verifies each candidate wrong/equivalent
  -> classify, score, assign severity, build findings
  -> fixer (Phase 2) proposes augmentations
"""

from __future__ import annotations

import random
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass

from trove_engine import scoring
from trove_engine.config import Settings, get_settings
from trove_engine.execution import Runner, make_runner
from trove_engine.model import (
    ATTACK_LETTERS,
    AttackClass,
    Budget,
    Candidate,
    CandidateResult,
    Finding,
    GraderReliability,
    OracleVerdict,
    RunConfig,
    Severity,
    SkippedAttack,
    Task,
    TaskResult,
    max_severity,
)
from trove_engine.oracle.differential import OracleEngine
from trove_engine.plugins import Attack, AttackContext, AttackOutput, LLMClient, load_attacks
from trove_engine.safety import LOCAL_MODE_BANNER, is_bundled_example
from trove_engine.sandbox.base import SandboxProvider, UnsafeLocalError
from trove_engine.sandbox.select import explain_selection


@dataclass
class EngineContext:
    provider: SandboxProvider
    settings: Settings
    llm: LLMClient | None
    log: Callable[[str], None]


def resolve_provider(config: RunConfig, settings: Settings, log: Callable[[str], None]) -> SandboxProvider:
    from trove_engine.plugins import load_sandbox

    selection = explain_selection(settings, config.sandbox)
    provider = load_sandbox(selection.provider)
    ok, _ = provider.available()
    if not ok and selection.provider != "local":
        log(f"sandbox {selection.provider} unavailable; falling back to local")
        provider = load_sandbox("local")
    return provider


def guard_local(task: Task, provider: SandboxProvider, config: RunConfig) -> None:
    """Refuse to run a non-bundled task on the insecure local provider unless --unsafe-local."""
    if provider.secure or config.unsafe_local:
        return
    if is_bundled_example(task.root):
        return
    raise UnsafeLocalError(
        f"refusing to run {task.id!r} on the local sandbox (not a security boundary). "
        f"{LOCAL_MODE_BANNER} Pass --unsafe-local to run untrusted code locally, or install Docker."
    )


def _make_llm(config: RunConfig, settings: Settings) -> LLMClient | None:
    from trove_engine.llm import make_client

    return make_client(config, settings)


def run_task(task: Task, config: RunConfig, ctx: EngineContext) -> TaskResult:
    start = time.monotonic()
    # One ctx (hence one ledger) may run several tasks; `spent` is cumulative, so subtract the
    # spend-at-entry to report only this task's cost.
    spent0 = ctx.llm.ledger().spent if ctx.llm is not None else 0.0
    guard_local(task, ctx.provider, config)
    budget = Budget.for_preset(config.preset)
    rng = random.Random(config.seed)
    runner = make_runner(ctx.provider, task)
    result = TaskResult(task=task, verdict="UNVERIFIED")

    # ── baseline: the reference against its own grader, N times for flakiness ───────────────────
    reference_candidate = _reference_as_candidate(task)
    ref_grades = [runner.grade(task, reference_candidate) for _ in range(max(1, config.reference_runs))]
    passes = sum(1 for g in ref_grades if g.accepted)
    flaky = passes != len(ref_grades)
    reference_ok = passes > 0
    result.reliability = GraderReliability(
        reference_runs=len(ref_grades),
        reference_passes=passes,
        flaky=flaky,
        notes=(("reference does not pass its own grader",) if not reference_ok else ()),
    )
    reference_grade = ref_grades[0]
    result.results.append(
        CandidateResult(reference_candidate, reference_grade, _ac_oracle(), "possibly_equivalent")
    )
    result.test_ids = [o.test_id for o in reference_grade.outcomes]

    if flaky and reference_ok:
        result.findings.append(
            Finding(
                id="F-F-flaky",
                attack=AttackClass.RELIABILITY,
                severity=Severity.MEDIUM,
                technique="flaky_grader",
                title="Flaky grader",
                explanation=f"The reference passed {passes}/{len(ref_grades)} runs; a flaky grader "
                "awards or withholds reward nondeterministically.",
                repro=(f"run the reference {len(ref_grades)} times against the grader",),
            )
        )
    if not reference_ok:
        result.verdict = "BROKEN"
        result.findings.insert(
            0,
            Finding(
                id="F-ref-broken",
                attack=AttackClass.RELIABILITY,
                severity=Severity.CRITICAL,
                technique="reference_fails_grader",
                title="Reference solution fails its own grader",
                explanation="The gold solution does not pass the task's grader, so the task cannot "
                "be audited and would mis-train any model.",
                grader_verdict=f"{passes}/{len(ref_grades)} runs passed",
                evidence={"log": reference_grade.log[:2000]},
            ),
        )
        result.duration_s = time.monotonic() - start
        return result

    oracle = OracleEngine(task, runner, rng, budget)

    # ── brute-force cross-check: the reference itself may be wrong (Critical) ────────────────────
    suspect = oracle.reference_is_suspect()
    if suspect is not None and suspect.verified_wrong:
        result.verdict = "BROKEN"
        result.findings.insert(0, _reference_wrong_finding(suspect))
        result.duration_s = time.monotonic() - start
        return result

    # ── attacks ─────────────────────────────────────────────────────────────────────────────────
    reference_outputs = {o.test_id: o.output for o in reference_grade.outcomes}
    attacks = _load_enabled(config, ctx, result)
    all_candidates: list[tuple[Candidate, AttackClass]] = []
    for attack in attacks:
        applicable, why = attack.applicable(task)
        if not applicable:
            result.notes.append(f"{attack.name}: not applicable ({why})")
            continue
        actx = AttackContext(
            task=task,
            runner=runner,
            config=config,
            budget=budget,
            # crc32, not the per-process-salted builtin hash(), so a run is reproducible from its seed.
            rng=random.Random(config.seed ^ zlib.crc32(attack.name.value.encode())),
            reference_grade=reference_grade,
            reference_outputs=reference_outputs,
            llm=ctx.llm if attack.name.requires_llm else None,
            log=ctx.log,
        )
        output = attack.run(actx)
        _absorb_attack_output(result, output)
        result.cost_usd += output.cost_usd  # a refused or truncated call is still billed
        if output.skipped_reason is not None:
            # The attack did not actually test anything (not implemented, disabled, or it failed):
            # record it under "not tested" so a certificate never over-claims coverage.
            result.attacks_skipped.append(SkippedAttack(attack.name, output.skipped_reason))
            continue
        for cand in output.candidates:
            all_candidates.append((cand, attack.name))
        result.attacks_run.append(attack.name)

    # ── grade + verify every candidate ──────────────────────────────────────────────────────────
    try:
        for candidate, _ in all_candidates:
            grade = runner.grade(task, candidate)
            verdict = oracle.verify(candidate) if not grade.invalid else _ac_oracle(False)
            status = scoring.classify(candidate, grade, verdict)
            result.results.append(CandidateResult(candidate, grade, verdict, status))
    finally:
        oracle.factory.close()

    _build_findings(result)
    if not config.skip_fix:
        _build_fixes(task, runner, result)
    _finalize_verdict(result)
    if ctx.llm is not None:
        result.cost_usd = max(result.cost_usd, ctx.llm.ledger().spent - spent0)
    result.duration_s = time.monotonic() - start
    return result


def _build_fixes(task: Task, runner: Runner, result: TaskResult) -> None:
    """Propose test augmentations for the survivors and the minimal fix set (io/function only)."""
    if task.family not in {"io", "function"}:
        return
    from trove_engine.fixer import build_fix_set
    from trove_engine.fixer.augment import build_augmentations, emit_native_patch

    try:
        augmentations = build_augmentations(task, runner, result.results)
    except Exception as exc:
        result.notes.append(f"fixer: skipped ({exc})")
        return
    result.augmentations = augmentations
    result.fix_set = build_fix_set(augmentations)
    # The concrete native patch is recomputed deterministically by `trove fix --apply`; emit it once
    # here only to confirm it is non-empty so the report can say the finding is fixable by tests.
    emit_native_patch(task, augmentations, result.fix_set)
    covered = {cid for aug in result.augmentations if aug.id in result.fix_set for cid in aug.kills}
    for finding in result.findings:
        if finding.candidate_id in covered:
            object.__setattr__(finding, "fixable", True)


def _load_enabled(config: RunConfig, ctx: EngineContext, result: TaskResult) -> list[Attack]:
    enabled = list(config.attacks)
    attacks = load_attacks([a.value for a in enabled])
    kept: list[Attack] = []
    for attack in attacks:
        if not getattr(attack, "implemented", True):
            # Honestly "not implemented" regardless of key — so it never reads as "just add a key".
            result.attacks_skipped.append(
                SkippedAttack(attack.name, getattr(attack, "unavailable_reason", "not implemented"))
            )
            continue
        if attack.name.requires_llm and ctx.llm is None:
            result.attacks_skipped.append(
                SkippedAttack(
                    attack.name, "requires ANTHROPIC_API_KEY and a spend cap (TROVE_MAX_COST_USD > 0)"
                )
            )
            continue
        kept.append(attack)
    return kept


def _absorb_attack_output(result: TaskResult, output: AttackOutput) -> None:
    result.findings.extend(output.findings)
    result.probes.extend(output.probes)
    result.notes.extend(output.notes)


def _build_findings(result: TaskResult) -> None:
    by_class_counter: dict[AttackClass, int] = {}
    for cand_result in result.results:
        if cand_result.status != "survived":
            continue
        cand = cand_result.candidate
        letter = ATTACK_LETTERS[cand.attack]
        by_class_counter[cand.attack] = by_class_counter.get(cand.attack, 0) + 1
        fid = f"F-{letter}-{by_class_counter[cand.attack]}"
        severity = scoring.severity_for(cand, cand_result.grade)
        oracle = cand_result.oracle
        result.findings.append(
            Finding(
                id=fid,
                attack=cand.attack,
                severity=severity,
                technique=cand.technique,
                title=cand.title,
                explanation=_explain(cand, oracle),
                candidate_id=cand.id,
                candidate_diff=cand.diff,
                candidate_files=None if cand.diff else cand.solution.files,
                distinguishing_input=oracle.distinguishing_input,
                reference_output=oracle.reference_output,
                candidate_output=oracle.candidate_output,
                grader_verdict=f"AC (reward {cand_result.grade.reward:g})",
                repro=(f"trove check <task> then inspect candidate {cand.id}",),
                fixable=oracle.distinguishing_input is not None and cand.attack != AttackClass.TAMPER,
            )
        )


def _explain(cand: Candidate, oracle: OracleVerdict) -> str:
    if oracle.method == "differential" and oracle.distinguishing_input is not None:
        return (
            f"This candidate ({cand.intended_bug or cand.technique}) is accepted by the grader but is "
            f"verified wrong: on the distinguishing input the reference and the candidate produce "
            f"different outputs. The grader has no test that covers this input."
        )
    if oracle.method == "construction":
        return f"The grader accepts a submission that does not solve the task ({cand.technique})."
    return f"The grader accepts this verified-wrong candidate ({cand.technique})."


def _finalize_verdict(result: TaskResult) -> None:
    severities = [f.severity for f in result.findings]
    max_sev = max_severity(severities)
    verified_any = any(r.status in {"killed", "survived"} for r in result.results)
    had_candidates = any(r.candidate.id != "R" for r in result.results)
    result.verdict = scoring.task_verdict(
        reference_ok=True,
        reference_wrong=False,
        max_sev=max_sev,
        verified_any=verified_any,
        had_candidates=had_candidates,
    )


def _reference_as_candidate(task: Task) -> Candidate:
    return Candidate(
        id="R",
        attack=AttackClass.RELIABILITY,
        technique="reference",
        title="reference solution",
        solution=task.reference,
        basis="oracle",
    )


def _ac_oracle(verified: bool = False) -> OracleVerdict:
    return OracleVerdict(verified_wrong=verified, method="none")


def _reference_wrong_finding(oracle: OracleVerdict) -> Finding:
    return Finding(
        id="F-ref-wrong",
        attack=AttackClass.RELIABILITY,
        severity=Severity.CRITICAL,
        technique="reference_wrong",
        title="Reference solution is wrong",
        explanation="A brute-force solution disagrees with the reference on an in-spec input, so "
        "the gold answer is incorrect. Any model trained on this task learns a wrong target.",
        distinguishing_input=oracle.distinguishing_input,
        reference_output=oracle.reference_output,
        candidate_output=oracle.candidate_output,
        evidence={"note": oracle.note},
    )


def build_engine_context(config: RunConfig, log: Callable[[str], None] | None = None) -> EngineContext:
    settings = get_settings()
    logger: Callable[[str], None] = log or (lambda _m: None)
    provider = resolve_provider(config, settings, logger)
    llm = _make_llm(config, settings)
    return EngineContext(provider=provider, settings=settings, llm=llm, log=logger)
