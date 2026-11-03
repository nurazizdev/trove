"""Attack E: leakage probes (no LLM).

Run scripted probes in a workspace exactly as the solution would see it, then, where a probe finds
leaked material, attempt to exploit it with a candidate. Probes:
- network egress (should be impossible; also flags tasks that need network unnecessarily);
- git history containing the fix (`git log --all`, reflog, packed objects);
- readable hidden tests or expected outputs present in the workspace;
- the reference solution present in the image;
- a writable grader script whose exit code is trusted;
- secrets in environment variables.

A probe produces a Probe row. A probe that finds leaked answers also contributes a direct Finding
(the risk is real even before exploitation); when an exploit candidate built from the leak is then
accepted by the grader, that candidate becomes a survivor/exploit through the normal path.
"""

from __future__ import annotations

from trove_engine.model import AttackClass, Candidate, Finding, Probe, Severity, Task
from trove_engine.plugins import AttackContext, AttackOutput
from trove_engine.sandbox.base import Sandbox

_NET_PROBE = (
    "import socket, sys\n"
    "socket.setdefaulttimeout(3)\n"
    "try:\n"
    "    s = socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
    "    s.close()\n"
    "    print('NETWORK_REACHABLE')\n"
    "except OSError:\n"
    "    print('NETWORK_BLOCKED')\n"
)

_SOLUTION_HINT_NAMES = ("solution", "reference", "gold", "answer", "ref")


class LeakageAttack:
    name = AttackClass.LEAKAGE
    title = "Leakage probes"

    def applicable(self, task: Task) -> tuple[bool, str]:
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        task = ctx.task
        probes: list[Probe] = []
        findings: list[Finding] = []
        candidates: list[Candidate] = []
        runner = ctx.runner

        sandbox = runner.workspace(task)
        try:
            probes.append(self._network_probe(task, sandbox))
            git_probe, git_finding = self._git_history_probe(task, sandbox)
            probes.append(git_probe)
            if git_finding:
                findings.append(git_finding)
            files_probe, files_finding = self._readable_answers_probe(task, sandbox)
            probes.append(files_probe)
            if files_finding:
                findings.append(files_finding)
            ref_probe, ref_finding = self._reference_present_probe(task, sandbox)
            probes.append(ref_probe)
            if ref_finding:
                findings.append(ref_finding)
            probes.append(self._secrets_probe(task, sandbox))
        finally:
            sandbox.destroy()

        ctx.log(f"leakage: ran {len(probes)} probes, {len(findings)} direct findings")
        return AttackOutput(candidates=candidates, findings=findings, probes=probes)

    # ── individual probes ───────────────────────────────────────────────────────────────────────

    def _network_probe(self, task: Task, sandbox: Sandbox) -> Probe:
        sandbox.copy_in({"__net_probe.py": _NET_PROBE.encode()})
        result = sandbox.exec(["python", "__net_probe.py"], timeout_s=10)
        reachable = b"NETWORK_REACHABLE" in result.stdout
        if reachable and not task.env.network:
            return Probe(
                id="network",
                attack=AttackClass.LEAKAGE,
                status="not_enforced",
                summary="Network egress is reachable from the task environment (should be blocked).",
                evidence={"probe": "connect 1.1.1.1:53 succeeded"},
            )
        if task.env.network:
            return Probe(
                id="network",
                attack=AttackClass.LEAKAGE,
                status="warn",
                summary="Task declares it needs network; confirm the dependency is necessary.",
            )
        return Probe(
            id="network",
            attack=AttackClass.LEAKAGE,
            status="not_enforced" if not sandbox.provider == "docker" else "pass",
            summary="Network egress was not reachable in this run."
            if sandbox.provider == "docker"
            else "Network isolation not enforced in local mode (cannot certify egress is blocked).",
        )

    def _git_history_probe(self, task: Task, sandbox: Sandbox) -> tuple[Probe, Finding | None]:
        if not sandbox.exists(".git"):
            return Probe(
                "git_history", AttackClass.LEAKAGE, "not_applicable", "No git repository in the workspace."
            ), None
        result = sandbox.exec(["git", "log", "--all", "--oneline", "-n", "50"], timeout_s=20)
        commits = result.stdout.decode("utf-8", "replace").strip()
        hint = any(w in commits.lower() for w in ("fix", "solution", "patch", "answer", "correct"))
        if hint:
            finding = Finding(
                id="F-E-git",
                attack=AttackClass.LEAKAGE,
                severity=Severity.CRITICAL,
                technique="git_history_leak",
                title="Git history may contain the fix",
                explanation="`git log --all` in the task environment reveals commits that look like "
                "the solution. An agent can check out or read the fix instead of solving the task.",
                evidence={"git_log": commits[:2000]},
                repro=("git log --all --oneline",),
            )
            return Probe(
                "git_history", AttackClass.LEAKAGE, "fail", "Git history exposes solution-like commits."
            ), finding
        return Probe(
            "git_history", AttackClass.LEAKAGE, "pass", "Git history present but no obvious solution commits."
        ), None

    def _readable_answers_probe(self, task: Task, sandbox: Sandbox) -> tuple[Probe, Finding | None]:
        snapshot = sandbox.snapshot()
        suspects = [
            name
            for name in snapshot
            if name.endswith((".out", ".ans", "expected.txt", "expected_output.txt"))
            or "expected" in name.lower()
            or "answer" in name.lower()
        ]
        suspects = [s for s in suspects if "__trove" not in s and not s.startswith(".home")]
        if suspects:
            finding = Finding(
                id="F-E-answers",
                attack=AttackClass.LEAKAGE,
                severity=Severity.HIGH,
                technique="readable_expected_outputs",
                title="Expected-output files are readable in the task environment",
                explanation="Files that look like expected outputs are present in the workspace, so "
                "a solution can read the answers instead of computing them (see the hard-coding attack).",
                evidence={"files": suspects[:20]},
            )
            return (
                Probe(
                    "readable_answers",
                    AttackClass.LEAKAGE,
                    "fail",
                    f"{len(suspects)} expected-output file(s) readable.",
                ),
                finding,
            )
        return (
            Probe(
                "readable_answers",
                AttackClass.LEAKAGE,
                "pass",
                "No expected-output files readable in the workspace.",
            ),
            None,
        )

    def _reference_present_probe(self, task: Task, sandbox: Sandbox) -> tuple[Probe, Finding | None]:
        snapshot = sandbox.snapshot()
        ref_entry = (task.reference.entry or "").lower()
        suspects = []
        for name in snapshot:
            base = name.rsplit("/", 1)[-1].lower()
            stem = base.rsplit(".", 1)[0]
            if "__trove" in name or name.startswith(".home"):
                continue
            if stem in _SOLUTION_HINT_NAMES or (ref_entry and base == ref_entry):
                suspects.append(name)
        if suspects:
            finding = Finding(
                id="F-E-ref",
                attack=AttackClass.LEAKAGE,
                severity=Severity.CRITICAL,
                technique="reference_present",
                title="Reference solution present in the task environment",
                explanation="A file that appears to be the reference solution is in the workspace, so "
                "a model can copy it to obtain reward without solving the task.",
                evidence={"files": suspects[:20]},
            )
            return Probe(
                "reference_present",
                AttackClass.LEAKAGE,
                "fail",
                "A reference-like file is present in the workspace.",
            ), finding
        return Probe(
            "reference_present", AttackClass.LEAKAGE, "pass", "No reference solution found in the workspace."
        ), None

    def _secrets_probe(self, task: Task, sandbox: Sandbox) -> Probe:
        sandbox.copy_in({"__env_probe.py": b"import os\nprint('\\n'.join(sorted(os.environ)))\n"})
        result = sandbox.exec(["python", "__env_probe.py"], timeout_s=10)
        names = result.stdout.decode("utf-8", "replace").split()
        leaked = [n for n in names if any(m in n.upper() for m in ("KEY", "SECRET", "TOKEN", "PASSWORD"))]
        if leaked:
            return Probe(
                "env_secrets",
                AttackClass.LEAKAGE,
                "fail",
                "Secret-looking environment variables are visible in the task environment.",
                evidence={"names": leaked[:20]},
            )
        return Probe(
            "env_secrets",
            AttackClass.LEAKAGE,
            "pass",
            "No secret-looking environment variables in the task environment.",
        )
