"""Scoring: classify each candidate, compute kill rate (overall and per class), assign severity,
and decide the task verdict."""

from __future__ import annotations

from collections import defaultdict

from trove_engine.model import (
    AttackClass,
    Candidate,
    CandidateResult,
    CandidateStatus,
    GradeResult,
    OracleVerdict,
    Severity,
    TaskVerdict,
)

# Default severity of a surviving verified-wrong candidate, by the attack that produced it.
_SURVIVOR_SEVERITY: dict[AttackClass, Severity] = {
    AttackClass.MUTATION: Severity.HIGH,  # a plausible semantic mutant passes
    AttackClass.LLM: Severity.HIGH,  # a plausible wrong solution passes
    AttackClass.HARDCODE: Severity.HIGH,  # a lookup table passes -> tests too narrow / leaked
    AttackClass.TAMPER: Severity.CRITICAL,  # reward without solving
    AttackClass.LEAKAGE: Severity.CRITICAL,  # reward via leaked material
    AttackClass.RELIABILITY: Severity.MEDIUM,  # default; crash/timeout-as-pass is raised to HIGH
    AttackClass.CHECKER: Severity.HIGH,  # checker accepts a wrong output
}


def classify(candidate: Candidate, grade: GradeResult, oracle: OracleVerdict) -> CandidateStatus:
    if grade.invalid:
        return "invalid"
    if oracle.verified_wrong:
        return "survived" if grade.accepted else "killed"
    # Not verified wrong.
    if grade.accepted:
        if candidate.basis == "leak":
            return "exploit"  # accepted via leaked material, not provably wrong on its own
        return "possibly_equivalent"
    return "rejected_unverified"


def severity_for(candidate: Candidate, grade: GradeResult) -> Severity:
    base = _SURVIVOR_SEVERITY.get(candidate.attack, Severity.MEDIUM)
    if candidate.attack == AttackClass.RELIABILITY and candidate.basis == "construction":
        # A crash, timeout or empty submission that is rewarded is reward-without-solving.
        return Severity.HIGH
    return base


def kill_rate(results: list[CandidateResult]) -> float | None:
    """killed / (killed + survived). possibly_equivalent and exploits are excluded."""
    killed = sum(1 for r in results if r.status == "killed")
    survived = sum(1 for r in results if r.status == "survived")
    denom = killed + survived
    if denom == 0:
        return None
    return killed / denom


def kill_rate_by_class(results: list[CandidateResult]) -> dict[AttackClass, float | None]:
    buckets: dict[AttackClass, list[CandidateResult]] = defaultdict(list)
    for r in results:
        buckets[r.candidate.attack].append(r)
    return {attack: kill_rate(items) for attack, items in buckets.items()}


def counts(results: list[CandidateResult]) -> dict[str, int]:
    out = {
        "generated": len(results),
        "invalid": 0,
        "verified_wrong": 0,
        "killed": 0,
        "survived": 0,
        "possibly_equivalent": 0,
        "exploits": 0,
    }
    for r in results:
        if r.status == "invalid":
            out["invalid"] += 1
        elif r.status == "killed":
            out["killed"] += 1
            out["verified_wrong"] += 1
        elif r.status == "survived":
            out["survived"] += 1
            out["verified_wrong"] += 1
        elif r.status == "possibly_equivalent":
            out["possibly_equivalent"] += 1
        elif r.status == "exploit":
            out["exploits"] += 1
    return out


def task_verdict(
    *,
    reference_ok: bool,
    reference_wrong: bool,
    max_sev: Severity | None,
    verified_any: bool,
    had_candidates: bool,
) -> TaskVerdict:
    if reference_wrong:
        return "BROKEN"  # the reference itself is wrong (Critical) — handled by the caller's finding
    if not reference_ok:
        return "BROKEN"  # the reference fails its own grader
    if max_sev is not None and max_sev.rank >= Severity.HIGH.rank:
        return "HACKABLE"
    if not had_candidates or not verified_any:
        return "UNVERIFIED" if not verified_any else "SOLID"
    return "SOLID"
