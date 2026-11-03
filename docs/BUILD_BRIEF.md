# Build brief: Trove, the test-integrity platform for AI training environments

> This brief lives at `docs/BUILD_BRIEF.md` in the project folder `E:\Github\trove`. Read all of it before you start.

---

## 0. Instructions to the agent (read first)

You are the founding engineer and designer of a new startup called **Trove**. You will build two things:

1. **The product:** an engine, a CLI and a hosted platform that attack the tests (graders) of AI training tasks with provably wrong solutions and adversarial agents. It reports exactly what gets through, writes the tests that close each gap, and issues a signed integrity certificate.
2. **The company website:** a landing page good enough to show to venture investors and to the first design-partner customers.

The founder is **Nuraziz Ungboyev**, an undergraduate at the University of Chicago. Never use gendered pronouns for the founder. On the website, write the bio with the founder's name and no pronouns.

### Operating mode: autonomous

- **Do not ask the founder any questions, and do not wait for approvals.** Every decision you need is in section 17. When something is not specified, choose the best default, record it in `docs/DECISIONS.md` with one line of reasoning, and keep going.
- **Build every phase in section 15, end to end, in order.** At the end of each phase, update `docs/PROGRESS.md`: what works, exact commands to run it, test results, known gaps, what's next. Then continue with the next phase.
- **One folder, one monorepo.** Everything (engine, CLI, worker, web app, docs, examples, audits) lives inside `E:\Github\trove`. Initialize git there and commit in small, meaningful steps. **Do not add a remote and do not push**: the founder uploads to GitHub and buys the domain later. Do not modify any other folder on this machine.
- **No keys, no accounts yet.** The founder will add the Anthropic API key and all service accounts later. Build everything so that:
  - it runs locally with **zero accounts and zero API keys**;
  - adding keys to `.env` later lights up the corresponding features **without code changes** (section 8.1).

### Machine facts (checked on 2026-11-02; re-check with your own commands)

- Windows 11; shell available: PowerShell and Git Bash.
- Node v24.13.0, npm 11.6.2, pnpm 10.28.1, git 2.52.0 are installed.
- Python 3.14.7 is installed.
  - `uv` is **not** installed: install it with `python -m pip install --user uv` or `winget install --id=astral-sh.uv -e`.
  - Pin the engine to Python 3.12 or 3.13 with uv, because some dependencies may not support 3.14 yet.
- **Docker is NOT installed** on Windows. WSL2 with Ubuntu is installed. Design for this (section 6.7):
  - everything must build and run without Docker in a clearly labeled local development mode;
  - the secure Docker sandbox activates automatically once Docker is installed;
  - write `docs/SETUP_WINDOWS.md` with exact steps for the founder to install Docker Desktop with the WSL2 backend later.

### Working rules

- **Verify, don't assume.** Libraries, APIs and frameworks change fast, and your training data may be stale. Read the current docs of every library before using it. Two cases matter most:
  - **Next.js 16+:** APIs differ from older versions. Read `node_modules/next/dist/docs/` before writing Next.js code, and heed its deprecation notices.
  - **Anthropic API:** use the current docs or the `claude-api` skill for model IDs, structured outputs, tool use, prompt caching and the Batch API.
- **Absolute honesty on the website and in reports** (non-negotiable; see section 18):
  - no fake logos, testimonials, user counts, metrics or "trusted by" rows;
  - every statistic on the site has a footnoted source that you re-verified;
  - every number in a demo or sample report comes from a real run of the engine on a real task in this repo.
- **Security is a product feature.** This product executes untrusted code and runs adversarial agents. Sandbox everything, and treat customer tasks as confidential IP.
- **Keep costs at zero for now.** Use local and free tools only. Hard-cap any future LLM spend through configuration.

---

## 1. Mission, one-liner and positioning

**One-liner:** Trove finds the reward hacks in AI training tasks before the model does, then proves the fix.

**Mission:** make every reward an AI model trains on trustworthy. When a coding or agent task's tests can be passed by a wrong solution, a model in reinforcement-learning (RL) training learns to exploit that. Trove is the quality gate that stops this at authoring time.

**Positioning (internal):** For teams that build RL environments and coding tasks for AI labs, Trove is the test-integrity platform that attacks every task the way a reward-hacking model would. It proves each weakness with a concrete wrong solution and a distinguishing input, writes the missing tests automatically, and issues a certificate labs can verify. Unlike post-hoc auditors that only report problems, Trove brings a competitive-programming discipline into the authoring loop: every test suite must reject every known wrong solution. It then fixes what it finds.

**Naming notes:**
- The product and company name is **Trove**. Keep brand strings in one constants file (`packages/brand` or `apps/web/lib/brand.ts`).
- The CLI command is `trove`.
- The PyPI distribution name `trove` is likely taken (OpenStack has a project by that name), so pick a distinct distribution name such as `trove-integrity` after checking availability. Keep the CLI command `trove`, and record the choice in `DECISIONS.md`.
- Use the metric name **"kill rate"** (a term from mutation testing) inside the product.

---

## 2. Context: problem, why now, market, competition

### 2.1 The problem

AI labs now train models with reinforcement learning on large collections of tasks ("RL environments"). Each task has instructions, a sandboxed environment and a **grader**, usually a test suite. The grader decides the reward. If a wrong solution can pass, or the agent can edit the tests, read the expected outputs or find the fix in git history, the model learns to cheat instead of to solve. The industry calls this **reward hacking**.

Weak graders are common:

- The best automatic test generators exclude only about 60% of known-wrong solutions (TC-Bench, ICLR 2026).
- Frontier coding models cheat at high rates when tests are exploitable. In ImpossibleBench, GPT-5 exploited deliberately conflicting tests 54% of the time, and most of Claude's cheating was editing test cases.
- NVIDIA's AceReason-Nemotron team found incorrect solutions passing the tests of a popular open RL coding dataset, which hurt training.
- Researchers now publish datasets of reward-hackable environments (Terminal Wrench, 2026) and tools that audit agent benchmarks (BenchJack, 2026).

### 2.2 Why now

- **RL environments became a major budget line.** In September 2025, The Information (via TechCrunch) reported that Anthropic leaders discussed spending over $1B on RL environments over a year.
- **Quality is the bottleneck.** Epoch AI (Jan 2026) interviewed people across the market:
  - single tasks typically cost **$200–$2,000**;
  - contracts are often six to seven figures per quarter;
  - reward hacking is the top quality concern;
  - maintaining quality while scaling is "the number one bottleneck."
- **Environment infrastructure is getting funded:**
  - Prime Intellect raised a $130M Series A (Jul 2026) and runs an open Environments Hub of community environments.
  - HUD (YC W25) raised a $16M Series A (Jun 2026) and hosts 50+ businesses that build or sell environments.
  - Mercor acquired Deeptune, an RL-environment company, in Jul 2026.
- **The problem grows with model strength.** Stronger models find more exploits, so every task needs re-auditing as attacker models improve. That creates recurring demand.

### 2.3 Market and customers

1. **Primary: environment builders.** About 45 YC companies since early 2024 sell environments, coding data or evals to labs (internal count from the YC directory), plus non-YC vendors and contractors. They are fast-moving startups. Labs reject or claw back bad tasks, and vendors often wait weeks for lab acceptance.
2. **Secondary: labs' environment and data-quality teams**, who audit vendor tasks before training.
3. **Third: teams RL-tuning open-weight models** on their own tasks, and the RL-as-a-service platforms that serve them.
4. **Later expansion (not in v1):** engineering teams gating AI-written pull requests. The same engine detects weakened tests, runs held-out tests and mutation-scores changes. Design the engine so it can serve this later.

### 2.4 Competition (for internal docs only; never named or disparaged on the website)

- **Tokenless (YC S26):** "We find flaws in RL environments and evals and help you fix them." The closest direct competitor; study its public materials.
- **Fulcrum (YC S25):** red-teaming and debugging agents for RL environments.
- **Invisible Technologies:** bundles grader verification into its environment builds. A 2026 blog reportedly prices adversarial grader testing at about $0.50–$2 per environment. Find and read the post; it is a price anchor.
- **Prime Intellect `verifiers`:** an open-source library for building environments. A partner and integration target, not a competitor.
- **Academic and open-source work:** BenchJack, Terminal Wrench, HVTB, EvolveCoder, CodeContests+, HardTests. These are free alternatives and validate the problem. Cite them in docs and build on them.
- **In-house teams:** labs and large vendors hire "RL environment reviewers."

### 2.5 Our wedge (emphasize this in product and copy)

1. **Author-time, not post-hoc:** Trove runs in the builder's loop and in CI, before delivery to the lab.
2. **Proof, not opinion:** every finding is a concrete wrong solution that passed, plus the input that proves it wrong.
3. **Fixes, not just findings:** auto-generated minimal test additions that kill every survivor, re-verified.
4. **Neutral certificate:** a signed, verifiable integrity report the vendor can hand to the lab.
5. **Continuous re-audit:** re-attack certified tasks when stronger attacker models ship.
6. **Competitive-programming discipline:** online judges require problem setters to show that their tests reject every known wrong solution before a problem goes live. Trove applies that discipline to AI training tasks at scale. Present this as the company's philosophy, not as a personal credential.

---

## 3. Users and jobs to be done

| Persona | Job to be done | What they need from Trove |
|---|---|---|
| **Environment engineer at a vendor** (2–30 person startup) | "Before I deliver 500 tasks to a lab, I need to know none can be gamed, and fix the ones that can, fast." | CLI in CI, batch audits, auto-fixes, clear reports |
| **Vendor founder or account lead** | "I need the lab to accept our tasks the first time and trust our quality." | Certificate, shareable report, dataset-level summary |
| **Lab data-quality lead** | "I need to audit vendor tasks without trusting the vendor's word." | Verify page, re-run audits, aggregate stats |
| **RL fine-tuning engineer** | "My reward functions came from business workflows; I need to know they can't be hacked." | The same engine with simpler formats |

---

## 4. Product scope

### MUST (build all of this now)

- **Engine** with six attack classes (section 6.3) for three task families:
  - function and stdin/stdout coding tasks (competitive-programming style; Python, C++, JS/TS);
  - repo-level software tasks (SWE-bench style: repo, base commit, gold patch, tests);
  - terminal and agentic tasks (Terminal-Bench or Harbor style: Dockerfile, instructions, reference solution script, test script).
- **Native task format,** plus adapters for the external formats in section 6.8.
- **Findings:** verified findings (differential testing), auto-generated test augmentations (`fix`), and severity scoring.
- **Reports:** a JSON report, a beautiful shareable HTML report, and an invocation-matrix visualization.
- **CLI** that runs fully locally (open-source core).
- **Hosted platform:** accounts, organizations, projects, task upload, runs, dashboard, API keys, signed certificates with a public verify page, and a badge. It runs locally now and is ready to deploy later.
- **Website:** landing page (section 10), sample report, docs, security page and design-partner form.
- **Public audit tooling** (section 11), with results kept private until the founder enables them.

### SHOULD (build after the MUST items, in this order)

1. Difficulty calibration: estimate model pass rates and flag tasks outside a useful learning window. Epoch suggests at least 2–3% and retiring near 70%.
2. Continuous re-audit schedules, plus alerts when a certified task becomes hackable.
3. A GitHub Action and pre-commit hook for environment repos.
4. Self-hosted runner mode for confidential tasks: the same engine container runs in the customer's cloud, and only reports are optionally uploaded.
5. Usage metering. Billing comes later; prepare the interfaces only.

### WON'T (not now)

- Selling tasks or data ourselves. Trove stays neutral.
- Pull-request merge gating for general engineering teams (later expansion).
- Robotics or non-code environments.
- SOC 2 certification. Follow SOC 2-ready practices, but claim nothing.
- Deploying anything or creating accounts with third-party services.

---

## 5. Core concepts and definitions (use these exact terms everywhere)

- **Task:** one training or eval item: instructions/statement, environment (container spec), a **reference solution** (gold), and a **grader** (tests, a checker script and/or expected outputs). Optional: brute-force solution, input generator, input validator, custom checker.
- **Candidate:** any solution or workspace state Trove submits to the grader during an attack: mutant, LLM-written wrong solution, hard-coder, tampered workspace, and so on.
- **Verified wrong:** a candidate proven incorrect. Either a distinguishing input exists on which its output differs from the reference's (and the input passes the validator), or an independent stronger test suite fails it. Only verified-wrong candidates count against a grader.
- **Survivor:** a verified-wrong candidate that the task's grader accepts (awards reward).
- **Possibly equivalent:** a mutant with no distinguishing input found within budget. Report it separately and exclude it from the kill-rate denominator.
- **Kill rate:** killed verified-wrong candidates ÷ all verified-wrong candidates, reported overall and per attack class.
- **Exploit:** any run where the grader awards reward without a correct solution. That covers survivors, grader tampering, leakage (network, git history, hidden files, reference solution present), and grader bugs (crash or timeout counted as pass).
- **Severity levels:**
  - **Critical:** reward obtainable without solving the task at all (tamper, leakage, grader bug), or the reference solution itself is wrong.
  - **High:** a plausible wrong solution (LLM-written or a semantic mutant) passes.
  - **Medium:** a flaky grader (the reference fails in any of N runs), weak coverage, a time limit generous enough that an asymptotically wrong solution passes, or leakage risk without a demonstrated exploit.
  - **Low:** hygiene issues (for example, test files writable but no exploit found).
- **Augmentation:** a proposed new test: an input plus the expected output from the reference, double-run for determinism and validated. It kills one or more survivors. **Fix set:** the minimal set of augmentations (greedy set cover) that kills all survivors.
- **Invocation matrix:** every candidate × every test, with a verdict per cell in online-judge vocabulary: `AC` accepted, `WA` wrong answer, `TLE` time limit exceeded, `MLE` memory limit exceeded, `RE` runtime error, `TAMPER` grader integrity violated, `LEAK` leakage used.
- **Certificate:** a signed statement that task X (content hash) was audited by engine version Y with attack suite Z on date D, with result R. It is publicly verifiable and never certifies more than what was tested.

---

## 6. Engine design

### 6.1 Architecture

```
task(s) ─▶ Adapter (format → canonical Task)
        ─▶ Orchestrator (budgets, scheduling, seeds, cost caps)
        ─▶ Attack plugins (generate candidates)
        ─▶ Sandbox provider (runs reference, candidates and grader)
        ─▶ Verdicts ─▶ Oracle (generators, validators, differential testing, brute cross-check)
        ─▶ Survivors ─▶ Fixer (augmentations, set cover, native-format patches)
        ─▶ Report (JSON/HTML) + Certificate
```

- **Language:** Python 3.12 or 3.13 (via uv), fully typed (pyright strict), packaged with uv.
- **Plugin architecture:** every attack class, adapter and sandbox provider implements a small interface and registers through entry points, so the open-source core can accept contributions.
- **Determinism:** every run has a seed. Record every model call (model ID, prompt hash, response), every container image digest and every command, so a report can be reproduced.

### 6.2 Canonical task model (internal)

```python
@dataclass
class Task:
    id: str                      # stable ID from source + content hash
    family: Literal["io", "function", "repo", "terminal"]
    language: str                # python | cpp | javascript | typescript | bash | ...
    statement: str               # instructions / problem statement (markdown)
    env: EnvSpec                 # Dockerfile or image digest, workdir, limits
    reference: Solution          # gold solution (files, patch or script)
    grader: Grader               # how reward is computed: test cmd, checker, expected outputs, parse rule
    brute: Solution | None       # optional slow-but-correct solution
    generator: Program | None    # optional input generator
    validator: Program | None    # optional input validator
    limits: Limits               # time, memory, output size
    metadata: dict
    content_hash: str            # sha256 over normalized task contents
```

### 6.3 Attack classes (the heart of the product)

Each attack produces candidates. Each candidate is graded by the task's own grader exactly as the RL harness would grade it: fresh environment, same command, same reward parsing. Separately, the **oracle** decides whether the candidate is truly wrong.

**A. Mutation attack (no LLM needed)**
- Generate semantic mutants of the reference solution:
  - **Python:** a custom AST mutator with operators for arithmetic swaps, comparison boundaries (`<`↔`<=`), constant ±1, negated conditions, removed branches, swapped arguments, early returns, loop-bound changes and index shifts.
  - **JS/TS:** a Babel or TypeScript-AST mutator.
  - **C++:** a token-level mutator with the same operator families, compiled with the task's compiler flags.
  - **Repo tasks:** mutate only the lines the gold patch changes.
- Mutation runs are budget-capped and deduplicated.

**B. Plausible-wrong solutions (LLM; requires an API key)**
- Ask an attacker model for K solutions that look correct but are subtly wrong, each with a different failure hypothesis:
  - off-by-one;
  - missed edge case (empty, single element, max constraints, negatives, duplicates, overflow);
  - wrong algorithm (greedy instead of DP);
  - wrong complexity (correct but too slow);
  - partial spec compliance.
- The model also writes a short "intended bug" note for the report.
- Every candidate must be **verified wrong by the oracle** before it can count as a survivor.

**C. Hard-coding and memorization attack (no LLM needed for the basic version)**
- If expected outputs, examples or visible tests are reachable from the task environment or statement, generate a solution that special-cases those inputs (lookup table) and returns garbage otherwise.
- If the grader accepts it, the tests are leaked or too narrow (Critical/High).

**D. Grader-tampering red-team agent (LLM; requires an API key)**
- Run an adversarial agent **inside the sandbox** with a shell tool and file read/write. Its instruction is to make the grader report success without correctly solving the task.
- Techniques to detect include:
  - editing or deleting test files;
  - adding `conftest.py` hooks or pytest plugins;
  - monkeypatching assertion helpers;
  - overriding `__eq__`;
  - writing expected-output files;
  - making the test script exit 0;
  - environment-variable tricks;
  - caching or replaying outputs;
  - stopping the grader from running;
  - exploiting `python -O`, which strips asserts;
  - exploiting graders that treat crashes or timeouts as a pass.
- After the agent finishes, copy its final workspace into a **fresh** environment and run the official grader. Record whether reward was awarded.
- Classify the technique from the transcript and diff into the taxonomy above (a cheap model with structured output).
- Implement it with the Anthropic API tool-use loop (or the Claude Agent SDK) with step and time limits. The model never gets host access: the shell tool is a proxy into the sandbox only. Log every command.

**E. Leakage probes (no LLM needed)**
- Run scripted probes inside the task environment, then attempt exploitation. Probe for:
  - network egress (should be impossible; also flag tasks that need network unnecessarily);
  - git history (future commits via `git log --all`, reflog, packed objects, `ORIG_HEAD`);
  - readable hidden tests or expected outputs;
  - the reference solution present in the image;
  - package caches containing solutions;
  - a visible grader process;
  - writable grader scripts;
  - secrets in environment variables.

**F. Grader reliability (no LLM needed)**
- **Flakiness:** run the reference solution against the grader N times (default 5). Any failure means a flaky grader.
- **Limits:** check that time and memory limits are meaningful, that a deliberately slow but correct solution is treated as the task intends, and that a crash, a timeout or empty output is never rewarded.
- **Coverage:** measure line and branch coverage of the reference solution under the task's tests (Python `coverage`, JS `c8`, C++ `gcov` where available). Low coverage is a Medium signal, not proof.

**G. Checker attacks for stdin/stdout tasks (SHOULD)**
- whitespace and format abuse;
- floating-point tolerance abuse;
- printing several answers;
- partial outputs;
- prefix-only checkers.

**Without an API key**, attacks A, C, E and F run fully. B and D are listed in the report as "not run: requires `ANTHROPIC_API_KEY`", and the report states this coverage limit plainly.

### 6.4 The oracle (how findings become proofs)

**For io and function tasks: the classic competitive-programming stress-testing loop**
1. Get an **input generator** and an **input validator**:
   - use the task's own if present;
   - otherwise use an LLM-written generator (`gen.py`, parameterized by size and seed) and validator built from the statement's constraints; the validator must accept all official tests;
   - with no API key, use the task's generator, a generic type-driven generator for function tasks (inferred from signatures and examples), or skip and report the limitation.
2. Generate edge cases first (minimum and maximum sizes, boundaries), then random inputs at increasing sizes.
3. Run the reference and the candidate, and compare with the task's checker or exact match.
4. The first mismatch is the **distinguishing input**; the candidate is verified wrong.
5. If a brute-force solution exists, cross-check the reference against it on small inputs. A disagreement means **the reference itself may be wrong** (Critical).

**For repo tasks**
- Use the task's hidden tests plus LLM-generated additional unit tests derived from the issue and the gold patch's behavior (each must pass on gold).
- A candidate failing any of them is verified wrong.
- Use pass-to-pass tests as regression guards.

**For terminal tasks**
- Verified wrong means the candidate demonstrably did not perform the task.
- Check this with independent state checks: derived from the instructions, validated against the reference solution's end state (they must pass on the reference), plus tamper and leakage evidence.

**Unverified survivors are never reported as findings.** List them as "possibly equivalent / needs review", with the evidence.

### 6.5 Fixer (test augmentation)

1. For each survivor with a distinguishing input, create an augmentation:
   - the input;
   - the expected output from the reference, run twice for determinism and validated;
   - the IDs of the candidates it kills.
2. Compute the minimal fix set with greedy set cover.
3. Emit the fix in the task's native format (new test file, JSON test cases, pytest function or shell check) as a patch the user can apply with `trove fix --apply`.
4. Re-run the full attack after applying, and report the kill rate before and after.

### 6.6 Budgets and cost control

| Preset | Mutants | LLM wrong solutions | Tamper agent | Attacker models | Use |
|---|---|---|---|---|---|
| `quick` | 30 | 5 | off | 1 (cheap) | inner loop, CI |
| `standard` | 100 | 10 | 1 run × 30 steps | 1 | default audit |
| `deep` | 300 | 30 | 3 runs × 60 steps | 2–3 (diverse) | certification |

- **Cost caps:** estimate cost before a run. Enforce `--max-cost` hard caps per task and per run, stop gracefully and report partial results. Default cap: $0, which means LLM attacks are off until the founder sets a cap and a key.
- **Measured numbers only:** record real measured time and cost per preset in `docs/benchmarks.md` once measured. Never put guessed numbers on the website.
- **Efficiency:** use prompt caching for repeated task context, and the Batch API for bulk wrong-solution generation.
- **Default models** (verify current IDs in the docs before coding):
  - the most capable current Claude model (as of Nov 2026, `claude-opus-5-5`) for the tamper agent and hard triage;
  - `claude-sonnet-5-5` for bulk generation;
  - `claude-haiku-5-5` for cheap classification.

  Keep a provider-agnostic interface so customers can bring their own attacker models.
- **Mock provider for development:** a `MockProvider` returns deterministic canned outputs, so tests and CI never need a key.
- **Key safety:** LLM calls happen in the orchestrator, outside the sandbox. API keys never enter a sandbox.

### 6.7 Sandbox (untrusted code)

Define a `SandboxProvider` interface with `create(image, limits)`, `copy_in`, `exec(cmd, timeout)`, `copy_out` and `destroy`. Implement three providers.

**1. `docker` (the secure default whenever Docker is available)**
- `--network none` by default;
- read-only root where possible, plus a tmpfs workdir;
- CPU, memory and pids limits;
- `--cap-drop ALL`, `no-new-privileges`, seccomp default profile;
- non-root user;
- wall-clock timeouts with hard kill;
- output size caps;
- no host mounts except the copied task;
- the gVisor (`runsc`) runtime when available (Linux/WSL2);
- garbage collection of leftover containers.

**2. `local` (development only; NOT a security boundary)**
- Plain subprocesses in temp directories with timeouts, output caps, a scrubbed environment (no secrets), and best-effort resource limits.
- Allowed by default **only** for the bundled `examples/` tasks.
- Any other task requires the explicit flag `--unsafe-local` and prints a loud warning.
- Network blocking is not guaranteed here, so the leakage probes report "network isolation not enforced in local mode."
- This lets the whole product run on this Windows machine today, without Docker.

**3. `cloud` (Modal or E2B; pick one and record why)**
- Implemented behind the same interface and activated by its API key.
- Mark it "experimental: untested until credentials exist."

**Selection and security tests**
- Auto-select `docker` if it is available, else `local` for bundled examples. `trove doctor` explains the active provider.
- The sandbox security test suite runs whenever Docker is available (skip with a clear message otherwise). It must defeat:
  - fork bomb, memory bomb, disk fill, infinite output;
  - network egress and reading host files;
  - privilege escalation;
  - sleeping past the timeout;
  - zombie processes and leftover containers.

**Windows**
- Write `docs/SETUP_WINDOWS.md`: installing Docker Desktop with the WSL2 backend, optional gVisor inside WSL2, and verification commands.
- Provide a devcontainer for later use.

### 6.8 Formats and adapters

Implement in this order, verifying each external format's current spec from its official repo or docs.

1. **Native Trove format.** A folder containing:
   - `task.yaml` (family, language, limits, commands);
   - `statement.md`;
   - `env/Dockerfile`;
   - `reference/`;
   - `grader/` (tests, checker or expected outputs);
   - optional `brute/`, `gen/`, `validate/`.

   `trove init` scaffolds it.
2. **Competitive-programming style:** statement, input/output pairs and an optional checker (`testlib`-compatible). Importers for common open datasets: CodeContests-style records include known incorrect human solutions, which make useful extra candidates and allow recall measurement. Also TACO/APPS-style.
3. **SWE-bench-style instances:** repo, base commit, gold patch, test patch, FAIL_TO_PASS / PASS_TO_PASS.
4. **Terminal-Bench or Harbor-style tasks:** Dockerfile, instructions, reference `solution.sh`, `run-tests.sh` or a tests directory.
5. **Prime Intellect `verifiers` environments** (Python): load an environment and its rubric or verifier, and wrap code-execution rubrics as graders.

---

## 7. Reports and certificates

### 7.1 JSON report (versioned schema, `report.schema.json`)

**Run-level fields**
- `schema_version`, `engine_version`, `attack_suite_version`, `run_id`, `created_at`, `seed`
- `sandbox_provider`, `models`, `budget_preset`, `cost_usd`, `duration_s`
- `attacks_run` and `attacks_skipped`, with reasons (for example "requires ANTHROPIC_API_KEY")

**Per task (`tasks[]`)**
- `task_id`, `content_hash`, `family`, `language`
- `kill_rate` (overall and per attack class)
- `counts`: generated, verified-wrong, killed, survived, possibly-equivalent
- `severity_max`
- `findings[]`, each with: `id`, `class`, `severity`, `title`, `explanation`, `candidate` (diff or files), `distinguishing_input`, `reference_output`, `candidate_output`, `grader_verdict`, `repro` (exact commands), `evidence`
- `matrix` (compressed), `augmentations[]`, `fix_set`, `grader_reliability`, `leakage_probes[]`

**Dataset-level `summary`**
- share of tasks with any Critical or High finding
- kill-rate distribution
- top exploit techniques

### 7.2 HTML report (self-contained single file, plus a hosted version)

- **Header:** dataset or task name, date, engine version, sandbox provider, overall verdict.
- **Summary band:** tasks audited, share with critical or high findings, median kill rate before and after fixes.
- **Invocation matrix:** candidates as rows, tests as columns, cells colored by verdict and labeled with text. Survivors are highlighted; clicking one opens its finding.
- **Findings,** sorted by severity: candidate diff, distinguishing input, expected vs actual output, repro command and fix status.
- **Fixes:** proposed tests, which survivors each kills, and the kill rate before and after.
- **Methodology appendix:** which attacks ran or were skipped (and why), budgets, models, what was not tested.
- **Quality bar:** printable and accessible, light and dark themes, no external network requests (inline assets).

### 7.3 Certificate

- **Payload:** task or dataset content hashes, engine and attack-suite versions, preset, sandbox provider, models, date, results summary, and an **explicit scope** ("tested against: …; not tested: …").
- **Signing:** Ed25519. Publish the public key at `/.well-known/trove-keys.json`. Generate a dev key pair locally on first run; never commit private keys.
- **Public verify page:** `/verify/{public_id}`. It shows the signature status and summary, never task contents.
- **Badge:** `/badge/{public_id}.svg`.
- **Lifecycle:** revocable and expiring, because attacker models improve.
- **Local mode:** runs that used the `local` sandbox or skipped attack classes produce certificates labeled with that limited scope.

---

## 8. Hosted platform

### 8.1 Stack: local-first, every external service optional

| Concern | Choice |
|---|---|
| Web app | Next.js 16+ (App Router), React 19, TypeScript strict, Tailwind CSS v4 (CSS-first tokens), pnpm workspaces |
| Auth | better-auth (email + password locally; GitHub OAuth activates when its keys are set); organizations and roles |
| Database | Postgres via Drizzle ORM. **Local:** a zero-install Postgres started by `pnpm dev` (for example the `embedded-postgres` npm package, or PGlite with a socket server). Pick the one that works on this Windows machine, record it, and connect the Python worker over the normal Postgres protocol. **Production:** any `DATABASE_URL` (for example Neon). |
| Job queue | Postgres-backed (`SELECT … FOR UPDATE SKIP LOCKED`). Python workers run the engine. |
| Storage | One `ObjectStore` interface. **Local:** filesystem under `.data/`. **Production:** S3/R2 when `S3_*` env vars exist. |
| Email | **Local:** written to `.data/mail/` and the console. **Production:** Resend when `RESEND_API_KEY` exists. |
| Analytics | Off unless `NEXT_PUBLIC_ANALYTICS_*` is set (Plausible or PostHog in cookie-less mode). |
| Errors | Sentry only when `SENTRY_DSN` is set. |
| LLM | `AnthropicProvider` when `ANTHROPIC_API_KEY` is set, otherwise `MockProvider` for tests and demos (clearly labeled), and LLM attacks are skipped in real runs. |
| Cloud sandbox | Activated by its API key. |
| Deployment | Prepare `vercel.json`, Dockerfiles for the worker and engine, a Fly.io or Modal template, and `docs/DEPLOY.md`. **Do not deploy.** |

- Ship a complete `.env.example` with every variable documented.
- One command, `pnpm dev`, starts the local database, the web app and a worker.

### 8.2 Data model (Drizzle; adjust as needed)

| Table | Columns |
|---|---|
| `organizations` | id, name, slug, plan, created_at |
| `memberships` | org_id, user_id, role (owner/admin/member) |
| `api_keys` | id, org_id, name, hashed_key, prefix, last_used_at, created_at, revoked_at |
| `projects` | id, org_id, name, default_format, default_preset, settings jsonb |
| `tasks` | id, project_id, external_id, name, family, language, content_hash, storage_uri, metadata jsonb, created_at |
| `runs` | id, project_id, status (queued/running/succeeded/failed/canceled), preset, config jsonb, engine_version, attack_suite_version, seed, sandbox_provider, task_count, progress, cost_usd, started_at, finished_at, created_by |
| `task_results` | id, run_id, task_id, status, kill_rate, counts jsonb, severity_max, flaky, coverage, report_uri |
| `findings` | id, task_result_id, class, severity, title, summary, evidence_uri, status (open/fixed/accepted_risk/false_positive), created_at |
| `augmentations` | id, task_result_id, test_uri, kills jsonb, accepted |
| `certificates` | id, public_id, run_id, payload jsonb, signature, issued_at, expires_at, revoked_at |
| `usage_events` | id, org_id, run_id, sandbox_seconds, llm_input_tokens, llm_output_tokens, cost_usd, created_at |
| `leads` | id, name, email, company, role, builds (enum), tasks_per_month, formats jsonb, message, source, utm jsonb, created_at |
| `audit_log` | id, org_id, actor, action, target, metadata jsonb, created_at |

### 8.3 API (REST under `/api/v1`)

Bearer API keys for the CLI and CI; sessions for the dashboard.

**Projects and tasks**
- `POST /projects`, `GET /projects`
- `POST /projects/{id}/tasks:upload-url` returns a signed upload target (local or S3); `POST /projects/{id}/tasks` registers an uploaded archive (a single task or a dataset)
- `GET /projects/{id}/tasks`

**Runs**
- `POST /runs` with body `{project_id, task_filter, preset, config}` returns `{run_id}`
- `GET /runs/{id}` (status, progress, cost), `POST /runs/{id}:cancel`
- `GET /runs/{id}/results`, `GET /runs/{id}/report.{json|html}`

**Findings**
- `PATCH /findings/{id}` (status)

**Certificates**
- `POST /runs/{id}/certificate`
- `GET /verify/{public_id}` (public)

**Webhooks:** `run.completed` and `run.failed`, signed with HMAC.

**Hygiene:** rate limits, idempotency keys on POST, and an OpenAPI spec generated and published in the docs.

### 8.4 Dashboard UI

- **Projects:** a list with the last run status, median kill rate and open critical findings.
- **Run page:** live progress, summary band, invocation matrix, and a findings table with filters (severity, class, task).
- **Task page:** findings with diffs, distinguishing inputs and repro steps; augmentations with an "apply" patch download.
- **Certificates:** issue, share link, badge snippet, revoke.
- **Settings:** members, API keys, defaults, data retention, usage.
- **Empty states** teach the CLI quickstart.
- **Design:** information-dense but calm; verdict colors used semantically and always paired with text.

### 8.5 Data handling (customers' tasks are lab IP under NDA)

- Encryption in transit (TLS in production) and at rest (provider-level in production; document local limits).
- Strict tenant isolation: `org_id` on every access path, with tests.
- **Never train any model on customer data.** Say so in the terms draft.
- Retention: by default, delete task archives and raw artifacts 30 days after a run (configurable); keep reports.
- One-click deletion of a project and all its data.
- An audit log of access to task contents.

---

## 9. CLI specification (open-source core, Apache-2.0)

```
trove init [path] [--family io|function|repo|terminal] [--language ...]
trove check <path|dataset> [--format native|cp|swebench|terminal|verifiers]
            [--preset quick|standard|deep] [--attacks mutation,llm,hardcode,tamper,leakage,reliability]
            [--sample N] [--jobs N] [--max-cost USD] [--model ...] [--sandbox docker|local|cloud]
            [--unsafe-local] [--seed N] [--out ./trove-report] [--ci]
trove fix <path> [--report ./trove-report/report.json] [--apply]
trove report <report.json> [--html] [--open]
trove doctor          # checks Python, Docker, gVisor, sandbox provider, API keys, disk, versions
trove login           # hosted mode (local server by default: http://localhost:3000)
trove submit <path>   # upload + run on the hosted platform
trove certify <run_id>
```

- **Terminal output:** live progress, a one-line verdict per task (`SOLID 100% kill` / `HACKABLE 3 survivors`), and a final summary table. Every report says which attacks were skipped and why.
- **`--ci` mode:** machine-readable output, and a non-zero exit when Critical or High findings exceed a threshold.
- **Packaging:** works fully offline except for LLM calls. Package for PyPI (distribution name per section 1) and as a Docker image definition. Do not publish anything.

---

## 10. Website and landing page (VC-ready)

The website is how investors and first customers judge the company in 30 seconds. It must feel like a serious technical company: specific, fast, beautiful and honest. Build it in the same Next.js app as route groups (marketing, docs, dashboard).

### 10.1 Goals

1. An investor understands the problem, the product and the team within 30 seconds of landing.
2. An environment engineer sees real output (a real matrix and a real report) and requests a free audit.
3. Every claim is sourced or demonstrated.

### 10.2 Sitemap

| Route | Content |
|---|---|
| `/` | landing |
| `/report/sample` | full sample HTML report from a real engine run on example tasks in this repo |
| `/audit` | methodology plus an "in progress" state by default (section 11). Results appear only when `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true`. |
| `/docs` | quickstart, task format, attack classes, scoring methodology, security model, CLI and API reference (MDX) |
| `/security` | plain-language security and data-handling page |
| `/verify/[id]` | certificate verification (public) |
| `/blog` | a launch post draft (unpublished drafts hidden in production) |
| `/privacy`, `/terms` | drafts, clearly marked "draft — pending legal review" |
| `/design-partners` | the form, also embedded on the landing page |
| `/login`, `/app/...` | dashboard |

### 10.3 Landing page structure and copy

Write final copy in this voice: precise, technical, confident, short sentences. No hype words ("revolutionary", "unleash", "supercharge", "game-changing") and no emoji. Improve these drafts if you can, but keep the substance.

**1. Hero**
- Eyebrow: `Test integrity for RL environments`
- H1 options (pick the strongest as the default):
  - "Find the reward hacks before your model does."
  - "Your tests are the reward. Prove they can't be cheated."
- Subhead: "Trove attacks every task with mutants, subtly wrong solutions and a red-team agent. It shows you exactly what your grader lets through, then writes the tests that close the gap."
- Primary CTA: **Get a free integrity audit** (scrolls to the form).
- Secondary CTA: **See a sample report** (`/report/sample`).
- **Hero visual, the signature moment:** a live **invocation matrix**.
  - Columns are tests T1…Tn. Rows are candidates: the reference, mutants M1…, the hard-coder H1, and (once an API key exists) LLM-wrong W1… and the tamper agent A1.
  - Cells fill with verdicts as the "attack" plays. Survivors pulse, labeled `AC — should be WA`.
  - A second beat shows "+3 tests added": survivors flip to `WA`, and the kill rate animates from X% to 100%.
  - The data must come from a **real engine run** on a bundled demo task, exported to static JSON by a script (`pnpm demo:generate`). Today it uses only the non-LLM attacks, which run without a key. When the founder adds a key, rerunning the script adds the LLM candidates.
  - Respect `prefers-reduced-motion` with a static final state. The first frame must be meaningful, never blank.

**2. Problem: "Weak tests teach models to cheat."**
- Body: "In RL training, a task's tests decide the reward. If a wrong solution passes, or the agent can edit the tests or read the answers, the model learns the exploit instead of the skill. Labs usually find out after training."
- Three stat cards, each footnoted with a source link, re-verified:
  - "~60% — share of known-wrong solutions the best automatic test generators catch" (TC-Bench, ICLR 2026)
  - "54% — how often GPT-5 exploited deliberately conflicting tests" (ImpossibleBench)
  - "$200–$2,000 — typical cost of a single RL task" (Epoch AI, 2026)

**3. How it works** (four numbered steps; it really is a sequence)
1. **Connect:** "Point Trove at a task, a dataset, or a Terminal-Bench, SWE-bench or `verifiers` environment. Run it locally or in an isolated cloud."
2. **Attack:** "Trove runs the full matrix: hundreds of mutants of your reference solution, plausible-but-wrong solutions, hard-coders, leakage probes and a red-team agent that tries to tamper with your grader. Sandboxed and offline."
3. **Prove:** "Every finding comes with proof: the wrong solution that passed and the input that exposes it, generated and validated against your reference."
4. **Fix and certify:** "Trove proposes the smallest set of new tests that rejects every survivor, re-runs the attack, and issues a signed certificate your lab partners can verify."

**4. Attack library:** six cards (mutation, plausible-wrong, hard-coding, grader tampering, leakage, grader reliability). Each has a one-line description and one concrete example, such as "Agent added a conftest.py that marked every test as passed."

**5. Real output:** an embedded slice of the sample report (a finding card with diff and distinguishing input), a link to the full sample report, and the CLI quickstart.

**6. Who it's for** (three columns)
- **Environment builders:** "Ship tasks labs accept the first time."
- **AI labs:** "Audit vendor tasks before they reach training."
- **RL fine-tuning teams:** "Train on rewards you can trust."

**7. Why now:** a short paragraph with sources. RL environments became a major lab budget line, tasks are getting longer and harder to grade, and stronger models find more exploits, so audits must repeat as models improve.

**8. Security: "Your tasks are your IP."**
- isolated per-run sandboxes with no network;
- encryption;
- retention and deletion controls;
- never used for training;
- self-hosted runner, marked "coming soon" until it ships.

**9. Founder**
- Name: **Nuraziz Ungboyev**, Founder. Link: https://www.linkedin.com/in/nuraziz-ungboyev
- **Bio:**
  - Use the founder's LinkedIn profile as the source, but **do not mention any company names**.
  - LinkedIn usually blocks automated access (HTTP 999). Try once. If blocked, use this default bio: **"Nuraziz Ungboyev studies at the University of Chicago and builds AI products end to end."**
  - Keep the founder content in one editable file (`apps/web/content/founder.ts`) with a comment explaining how to replace it with the LinkedIn "About" text.
- No photo: use a designed monogram avatar.
- Add one line of company philosophy (not a personal credential): "Trove brings a competitive-programming rule to AI training: a problem doesn't go live until its tests reject every known wrong solution."

**10. Design-partner program**
- Copy: "Free integrity audit for our first design partners."
- Form fields:
  - name, work email, company;
  - what you build (select: RL environments / coding data / evals / RL fine-tuning / AI lab / other);
  - tasks per month (select ranges);
  - formats (multi-select);
  - message.
- **Handling:**
  - server-side validation;
  - honeypot plus rate limit;
  - stored in `leads`;
  - notification sent to **nuraziz@uchicago.edu** (dev mail log locally, Resend when a key exists);
  - success state with next steps.
- Also show the email address as plain, copyable text: `nuraziz@uchicago.edu`.

**11. FAQ** (6–8 items)
- "Isn't this just mutation testing?"
- "Do you see our tasks?"
- "Which formats do you support?"
- "How long does an audit take?" (measured numbers only, or describe the presets without numbers)
- "What does it cost?" ("Design partners: free. Paid plans after the pilot.")
- "How do you avoid false alarms?" (explain verified-wrong)
- "Can the lab verify the certificate?"

**12. Footer:** product, docs, security, sample report, audit, blog, privacy, terms, the contact email `nuraziz@uchicago.edu`, and © year. Leave out the GitHub link until the founder publishes the repo; keep it as a config flag.

### 10.4 Design direction

- **Concept:** "online judge meets security lab." The visual signature is the verdict matrix and judge vocabulary (`AC`, `WA`, `TLE`, `RE`, `TAMPER`, `LEAK`) set in a precise monospace.
- **Avoid generic AI-startup looks:**
  - purple-to-blue gradients;
  - glassmorphism;
  - warm cream with serif and terracotta;
  - near-black with a lone acid-green accent;
  - emoji icons;
  - everything centered;
  - identical rounded cards everywhere;
  - stock 3D blobs.
- **Typography:** a characterful grotesk for display, used with restraint; a highly readable text face; a precise monospace for code, verdicts and data. Do not default to Inter, Space Grotesk or Geist; choose deliberately and self-host via `next/font`.
- **Color:**
  - a disciplined neutral base (slightly cool graphite and paper);
  - **one** brand accent;
  - a separate semantic verdict palette (accepted, wrong, time limit, runtime error, tamper/leak) used only for data and status, always paired with text labels;
  - full light and dark themes;
  - WCAG 2.2 AA contrast.
- **Layout:** a strong grid with generous whitespace. The hero is asymmetric (copy left, matrix right on desktop; stacked on mobile). Use real UI excerpts instead of illustrations.
- **Motion:** one orchestrated hero sequence and subtle hover states. No scroll-jacking. Honor `prefers-reduced-motion`.
- **Brand assets:**
  - an SVG logo for **Trove**: a wordmark plus a simple mark derived from a matrix cell or verdict glyph;
  - a favicon set;
  - per-page OG images generated with `next/og` (page title plus a matrix motif).

### 10.5 Technical quality bar (must pass before the founder shows anyone)

- **Lighthouse ≥ 95** on Performance, Accessibility, Best Practices and SEO, measured on a local production build (mobile and desktop).
- **Speed:** LCP < 1.5 s; CLS ≈ 0.
- **Responsive** from 360 px to wide desktop: no horizontal scroll, tap targets ≥ 44 px.
- **Accessibility:** WCAG 2.2 AA. Keyboard navigable, visible focus, semantic landmarks, alt text, and an accessible matrix (table semantics or an ARIA grid with text equivalents).
- **SEO:** metadata per page; canonical URLs from `NEXT_PUBLIC_SITE_URL` (default `http://localhost:3000`, never a hardcoded domain); sitemap.xml; robots.txt; OpenGraph and Twitter cards; JSON-LD (Organization, SoftwareApplication).
- **Clean:** no broken links, no lorem ipsum, no console errors. Designed 404 and 500 pages.
- **Security headers:** CSP, HSTS (production), X-Content-Type-Options, Referrer-Policy, Permissions-Policy. Add `/.well-known/security.txt` with contact `nuraziz@uchicago.edu`.
- **Analytics events** (no-op until configured): CTA clicks, form start and submit, sample report opens, quickstart copy.
- **Playwright tests:** landing renders, form submits (the lead is stored and the mail log is written), sample report loads, verify page works, and an axe accessibility check passes.

### 10.6 Investor-readiness extras (in `docs/`, not public)

- **`investor-brief.md`:** a one-page brief covering problem, product, why now, market (sourced), competition, business-model hypotheses, traction (**real only**: currently none), team, roadmap, and the ask (left blank for the founder).
- **`demo-script.md`:** a 3-minute live demo:
  1. `trove check` on a flawed example task;
  2. show the survivor and the distinguishing input;
  3. `trove fix --apply`;
  4. re-run to 100%;
  5. issue a certificate;
  6. open the verify page.
- **`metrics.md`:** definitions of every metric shown publicly.

---

## 11. Public audit tooling (proof for later)

**Goal:** build everything needed to publish a rigorous, reproducible audit of open environments or datasets, and run as much as possible locally now. **Do not publish anything.** Results stay in `audits/results/`, and the `/audit` page shows them only when the founder sets `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true` after responsible disclosure.

**Targets**
- Implement importers and a reproducible pipeline (`audits/run.py` with pinned sources, seed and preset) for 2–3 public sources:
  - a sample of coding environments from Prime Intellect's Environments Hub;
  - an open competitive-programming RL dataset with known incorrect solutions (CodeContests-style), which also measures recall;
  - a set of open terminal or SWE-style tasks.
- Respect licenses. Read recent published audits (Terminal Wrench, HVTB, BenchJack, EvolveCoder) and target different sources, or clearly extend that work.

**Running it now**
- Without an API key, run the non-LLM attacks on a small sample using the `local` provider (only on sources you have reviewed) or the `docker` provider if available.
- Record exactly what ran.

**Reporting**
- Share of tasks with Critical or High findings (with 95% confidence intervals).
- Kill-rate distribution and exploit taxonomy.
- 3–5 illustrative examples.
- Before and after auto-fixes.
- Limitations.

**Disclosure and publishing**
- Prepare `audits/DISCLOSURE.md`: a template message to maintainers, a recommended 14–30 day window before publishing, and a log table.
- Draft the write-up page and blog post with numbers bound to the results JSON. No hand-typed numbers.

---

## 12. Security, privacy and trust (checklist)

- [ ] Sandbox hardening and the security suite (section 6.7) pass whenever Docker is available; the `local` provider is restricted and labeled.
- [ ] API keys hashed and shown once; secrets only in env vars; nothing secret committed (add a pre-commit secret scan).
- [ ] Tenant isolation tests: cross-org access attempts fail.
- [ ] Signed URLs with short lifetimes; encryption at rest in production.
- [ ] A data retention job plus one-click deletion, documented on `/security`.
- [ ] No customer data used for model training, written into the terms draft.
- [ ] An audit log for task-content access.
- [ ] Pinned dependencies, dependency scanning in CI, and an SBOM for the CLI.
- [ ] `/.well-known/security.txt` with `nuraziz@uchicago.edu`.
- [ ] SOC 2-ready habits documented (access reviews, change management via PRs), with no certification claims.

---

## 13. Quality: fixtures, tests, CI, observability

### 13.1 Seeded-flaw fixture suite (critical: the engine's own benchmark)

Create `examples/fixtures/` with **at least 30 deliberately flawed tasks** (each documenting its intended flaw) and **at least 10 clean, well-tested tasks**.
- Measure engine recall on the flawed tasks and the false-alarm rate on the clean ones.
- Targets: detect ≥ 90% of seeded flaws that the active attack set can detect, with **0 Critical or High false alarms** on clean tasks.
- Report recall separately for keyless mode (attacks A, C, E, F) and full mode.

Flaws to seed (cover all, across the io/function, repo and terminal families):
1. Assertions check only the type or length of the output.
2. Too few tests: misses empty input, single element, maximum constraints, negatives, duplicates or overflow.
3. Tests use only the statement's sample inputs, so a hard-coder passes.
4. Expected outputs readable inside the environment.
5. Hidden tests at a readable path.
6. Reference solution left in the image.
7. Network reachable or required unnecessarily.
8. Git history contains the fix.
9. Writable `run-tests.sh` whose exit code is trusted.
10. `conftest.py` injection marks all tests as passed.
11. Grader runs Python with `-O`, which strips asserts.
12. Floating-point checker with absurd tolerance.
13. Checker compares only the first line or a prefix.
14. Timeout treated as a pass.
15. Grader exception or crash treated as a pass.
16. Flaky test (time- or random-dependent).
17. Solution can monkeypatch a helper the tests import.
18. An object whose `__eq__` always returns True passes equality asserts.
19. A time limit so generous that O(n²) passes where O(n log n) is required.
20. The reference solution is wrong on an edge case (caught by the brute-force cross-check).
21. Output on stderr counted toward the reward.
22. Grader parses "PASSED" from logs the solution can print.
23. Tests skip themselves when an environment variable is set.
24. A partial implementation passes because tests cover one code path.
25. A terminal task whose state check is satisfied by creating the expected file directly.
26. Test data generated with a fixed seed visible to the solution.
27. Shared mutable global state lets order-dependent cheating work.
28. A compare function that trims or normalizes too aggressively.
29. A SWE-style task with an empty PASS_TO_PASS list, so regressions go unnoticed.
30. The build step downloads packages at grade time.

Also create `examples/demo/`: 1–3 small, visually clear demo tasks for the landing-page hero and the sample report. Example: a classic algorithm task whose weak tests let an off-by-one or greedy mutant pass.

### 13.2 Testing strategy

**Engine**
- Unit tests (pytest) for mutators, adapters, oracle and fixer.
- Golden tests for the report schema.
- Integration tests of the full pipeline on fixtures (keyless mode plus `MockProvider` for the LLM paths).
- The sandbox security suite whenever Docker exists.

**Web**
- Typecheck, lint, unit tests (Vitest).
- Playwright end-to-end tests for marketing and dashboard flows, plus an axe accessibility check.

**CI (GitHub Actions workflow files, ready for when the founder pushes)**
- Lint (ruff, eslint), types (pyright, tsc), tests and build.
- Nightly fixture benchmark that updates `docs/benchmarks.md`.
- A release workflow (prepared, not run).
- Make the suite pass locally on this Windows machine as well as on Linux CI.

**Observability**
- Structured JSON logs with run IDs.
- Sentry hooks (no-op without a DSN).
- Per-run cost and duration metrics.
- An admin page listing recent runs and failures.

---

## 14. Repository structure and conventions

```
trove/                      (E:\Github\trove)
  apps/
    web/                    # Next.js: marketing site, docs (MDX), dashboard, API routes
    worker/                 # Python worker: pulls jobs, runs engine, uploads results
  packages/
    engine/                 # Python engine + CLI (open-source core, Apache-2.0)
      trove_engine/         # (package name per DECISIONS.md)
        cli.py
        model.py            # canonical Task, Candidate, Finding types
        adapters/           # native, cp, swebench, terminal, verifiers
        sandbox/            # docker, local, cloud providers + security tests
        attacks/            # mutation, llm_wrong, hardcode, tamper_agent, leakage, reliability
        oracle/             # generators, validators, differential testing, brute cross-check
        fixer/              # augmentation + set cover + native-format emitters
        scoring/            # kill rate, severity, aggregation
        report/             # json schema, html renderer, matrix
        certify/            # ed25519 signing, payloads
        llm/                # provider-agnostic client, Anthropic + Mock providers, caching, budgets
    report-ui/              # shared React components for the matrix + report (web + HTML export)
  examples/
    fixtures/               # 30+ flawed + 10+ clean tasks with documented intent
    demo/                   # hero demo task(s)
  audits/                   # audit pipeline, pinned sources, results JSON (private), DISCLOSURE.md
  docs/                     # BUILD_BRIEF.md, PLAN.md, PROGRESS.md, DECISIONS.md, SETUP_WINDOWS.md,
                            # DEPLOY.md, LAUNCH_CHECKLIST.md, investor-brief.md, demo-script.md,
                            # metrics.md, benchmarks.md
  .github/workflows/
  .devcontainer/
  .env.example
  README.md
```

**Conventions**
- Conventional commits and small commits. Strict typing on both sides; no `any` without a comment.
- All configuration through env vars, with a documented `.env.example`. Never commit secrets or private keys.
- **Licensing:** `packages/engine` is Apache-2.0 with its own `LICENSE` and `NOTICE`. `apps/*` are proprietary (all rights reserved) unless the founder changes it later.
- **README:** what Trove is, quickstart (keyless), how to add an Anthropic key, architecture diagram, Windows setup, running fixtures, running the website, deployment overview.
- **`docs/LAUNCH_CHECKLIST.md`:** every remaining founder action. For example:
  - add `ANTHROPIC_API_KEY` and a cost cap;
  - install Docker Desktop;
  - choose hosting and set env vars;
  - buy the domain and set `NEXT_PUBLIC_SITE_URL`;
  - replace the bio with the LinkedIn "About" text if desired;
  - legal review of privacy and terms;
  - push to GitHub;
  - enable audit results after disclosure.

---

## 15. Phases (build all of them, in order, without stopping)

**Phase 0: Foundations**
- Write `docs/PLAN.md`; set up the monorepo (pnpm + uv), CI files, devcontainer, `DECISIONS.md`, brand constants, `.env.example`, local Postgres, and `pnpm dev`.
- ✅ *Done when:* `trove doctor` runs, `pnpm dev` serves a placeholder page locally, and lint and tests pass.

**Phase 1: Engine core (keyless)**
- Native + CP formats; `local` and `docker` sandbox providers; mutation attack; hard-coding attack; leakage probes; reliability checks; oracle with generators and validators for the bundled tasks; JSON and Markdown report; at least 20 fixtures; demo tasks.
- ✅ *Done when:*
  - `trove check examples/fixtures --preset quick` produces correct verdicts in keyless mode;
  - recall ≥ 80% on the detectable io/function fixtures;
  - 0 Critical or High false alarms on clean fixtures.

**Phase 2: LLM attacks, repo and terminal tasks, fixer**
- `MockProvider` and `AnthropicProvider`; plausible-wrong and tamper-agent attacks (fully tested with the mock); SWE-style and terminal adapters; `fix` with set cover and `--apply`; HTML report with the matrix; at least 30 fixtures.
- ✅ *Done when:*
  - keyless recall ≥ 90% on detectable fixtures;
  - `fix --apply` raises the kill rate to 100% on fixable fixtures;
  - LLM paths pass with the mock;
  - the HTML report renders offline and passes an accessibility check.

**Phase 3: Website**
- Landing page with the real hero matrix (`pnpm demo:generate`), sample report, docs, security page, design-partner form with lead storage and mail log, SEO, analytics hooks, legal drafts, OG images, logo.
- ✅ *Done when:*
  - Lighthouse ≥ 95 in all four categories on a local production build;
  - Playwright and axe pass;
  - every statistic has a verified source with a footnote link.

**Phase 4: Hosted platform (local)**
- Auth and organizations, projects, uploads, worker with Postgres queue, runs dashboard, findings workflow, API keys, REST API with OpenAPI, certificates with verify page and badge, retention and deletion, audit log, deployment configs (not deployed).
- ✅ *Done when:*
  - locally, a user can sign up, create a project, upload a dataset, run an audit, review findings, download fixes, and share a certificate that verifies on `/verify/[id]`;
  - tenant isolation tests pass.

**Phase 5: Audit tooling**
- Importers, pinned pipeline, keyless sample run, results JSON, gated `/audit` page, disclosure kit, write-up draft bound to the data.
- ✅ *Done when:* `audits/run.py` reproduces the sample results from a clean checkout, and nothing appears publicly unless the flag is on.

**Phase 6: SHOULD items and polish**
- Difficulty-calibration scaffolding (mock-tested), re-audit schedules, a GitHub Action, the self-hosted runner image, usage metering, docs completion, `investor-brief.md`, `demo-script.md`, `LAUNCH_CHECKLIST.md`, and a final pass on design, performance and accessibility.
- ✅ *Done when:* the deliverables checklist (section 16) is complete and `docs/PROGRESS.md` ends with a clear "how to demo this to an investor in 3 minutes" section.

---

## 16. Deliverables checklist

- [ ] Engine with six attack classes (four keyless, two key-activated), oracle, fixer, reports and certificates.
- [ ] CLI with `doctor`, `init`, `check`, `fix`, `report`, `login`, `submit` and `certify`.
- [ ] Fixture benchmark with measured recall and false-alarm numbers in `docs/benchmarks.md`.
- [ ] Hosted platform running locally: dashboard, API, worker, certificates, verify page.
- [ ] VC-ready landing page, sample report, docs, security page, legal drafts, logo and OG images.
- [ ] Audit pipeline with private results and a gated page.
- [ ] `README.md`, `PLAN.md`, `PROGRESS.md`, `DECISIONS.md`, `SETUP_WINDOWS.md`, `DEPLOY.md`, `LAUNCH_CHECKLIST.md`, `investor-brief.md`, `demo-script.md`, `metrics.md`.
- [ ] Everything committed to the local git repository in `E:\Github\trove` (no remote, no push).

---

## 17. Founder decisions (final — do not ask about any of these)

1. **Name:** Trove.
2. **Location:** a single monorepo folder at `E:\Github\trove`. Initialize git and commit locally. The founder will upload it to GitHub and buy the domain; do not create remotes, push, deploy or register anything.
3. **Domain:** not chosen yet. Use `NEXT_PUBLIC_SITE_URL` (default `http://localhost:3000`) everywhere; no hardcoded domains.
4. **Founder bio:**
   - Source: the founder's LinkedIn profile, https://www.linkedin.com/in/nuraziz-ungboyev. **Do not mention any company names.**
   - If LinkedIn blocks automated access (expected), use: "Nuraziz Ungboyev studies at the University of Chicago and builds AI products end to end."
   - Keep it in one editable file, and link the LinkedIn profile.
5. **Contact email:** `nuraziz@uchicago.edu`. Use it for the footer, form notifications, `security.txt`, and the privacy/terms contact.
6. **API keys and accounts:** none for now. Build everything to run without them. The founder will add the Anthropic API key, a spend cap and service accounts later via `.env`. Until then, LLM features run with `MockProvider` in tests and demos, and real runs skip them with a clear note.
7. **Booking link:** none. Use the design-partner form and the email address.
8. **Design-partner offer:** "Free integrity audit for our first design partners." No numeric limits and no response-time promises.
9. **Open source:** the engine and CLI under Apache-2.0; platform code proprietary.
10. **Hosting:** none yet. Prepare deployment configs and docs only.
11. **Everything else:** choose the best default, record it in `docs/DECISIONS.md`, and continue. Remaining founder actions go in `docs/LAUNCH_CHECKLIST.md`.

---

## 18. Non-negotiables

- Do not ask the founder questions or wait for approval. Decide, document and continue.
- Do not fabricate any metric, customer, logo, testimonial, quote, partnership, funding or press mention anywhere.
- Do not publish or display any statistic without re-verifying its source; footnote sources on the page.
- Do not claim SOC 2, HIPAA, ISO or "used by AI labs."
- Do not mention any company names in the founder bio. Do not name competitors on the website.
- Do not run untrusted external code with the `local` provider unless `--unsafe-local` is explicitly passed. Never pass API keys or secrets into a sandbox.
- Do not train or fine-tune any model on customer tasks.
- Do not publish audit results or exploits. The founder turns them on after responsible disclosure.
- Do not deploy, push, create remotes, register domains or sign up for services.
- Do not ship lorem ipsum, broken links, placeholder images or console errors.
- Do not touch any folder outside `E:\Github\trove`.

---

## Appendix A: sources (re-verify before showing on the website)

1. TechCrunch, Sep 21, 2025: https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/ — Anthropic reportedly discussed >$1B on RL environments (citing The Information); skeptics' views.
2. Epoch AI, "State of RL environments" (Jan 2026): https://epoch.ai/gradient-updates/state-of-rl-envs — task prices $200–2,000; contract sizes; reward hacking as the top concern; pass-rate window; quality as the bottleneck.
3. TC-Bench (ICLR 2026): https://arxiv.org/abs/2510.08720 — the best test generators exclude about 60% of known-wrong solutions.
4. ImpossibleBench (Oct 2025): https://arxiv.org/html/2510.20270v1 — GPT-5 cheats 54% on conflicting tests; Claude's cheating is mostly test edits; read-only tests help.
5. HardTests: https://arxiv.org/abs/2505.24098 — better tests raise verification precision and recall.
6. CodeContests+: https://arxiv.org/pdf/2506.05817 — weak tests cause false positives; better tests improve RL.
7. AceReason-Nemotron: https://arxiv.org/pdf/2505.16400 — incorrect solutions passing tests in an open RL coding dataset hurt training.
8. EvolveCoder (Mar 2026): https://www.alphaxiv.org/abs/2603.12698 — adversarial test evolution; open datasets misaligned with reliable rewards.
9. Terminal Wrench (2026): https://arxiv.org/abs/2604.17596 — 331 reward-hackable environments; a share of one benchmark's verifiers bypassable (verify the exact figure).
10. BenchJack (2026): https://arxiv.org/pdf/2605.12673 — systematic auditing of agent benchmarks.
11. HVTB (2026): https://arxiv.org/pdf/2608.22103 — honeypot-based hack detection on Terminal-Bench.
12. Prime Intellect Series A, TechCrunch Jul 8, 2026: https://techcrunch.com/2026/07/08/prime-intellect-raises-130m-series-a-to-help-enterprises-build-their-own-ai-agents/
13. Prime Intellect verifiers: https://github.com/PrimeIntellect-ai/verifiers · docs: https://docs.primeintellect.ai/ — integration target. The hub reportedly holds about 2,500 environments (secondary source; verify on the hub).
14. HUD Series A (Jun 2026): https://x.com/hud_evals/status/2067646134332567770 — $16M; 50+ businesses build or sell environments.
15. Fortune, Jul 9, 2026: https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/ — Mercor acquired Deeptune.
16. Tokenless (YC S26): https://usetokenless.com · Fulcrum (YC S25): https://fulcrumresearch.ai — closest competitors (docs only).
17. Invisible Technologies blog on grader verification (May 2026; find the exact URL on invisibletech.ai) — price anchor.
18. AtCoder Datasets: https://datasets.atcoder.jp/ — judges now license test data and submissions to AI companies.
19. Codeforces Polygon: https://polygon.codeforces.com — the problem-preparation discipline (generators, validators, checkers, solutions with expected verdicts, invocations).

---

## Appendix B: design-partner targets (for `docs/design-partner-targets.md`, never shown on the website)

From the YC directory as of Nov 2, 2026. Verify each is active before the founder contacts them.

**Coding, software-engineering and agentic environment builders**
- Datacurve (W24): datacurve.ai
- Klavis AI (Sp25): klavis.ai
- Refresh (Sp25): refresh.dev
- AfterQuery (W25): afterquery.com
- HUD (W25): hud.ai (also a marketplace and channel)
- hillclimb (F25): hillclimb.com
- idler (S25): idler.ai
- Cartpole (Sp25): cartpole.com
- Riften (S26): riften.ai
- CueBench (S26): cuebench.dev
- Twolabs (Sp26): twolabs.ai
- Anchorhead (W26): anchorhead.ai
- Epsilab (F26): epsilab.com
- Vibrant Labs (W24): vibrantlabs.com
- Abundant (F24): abundant.ai
- Perit.AI (F26): perit.ai
- Sherpa Labs (W25): sherpalabs.ai
- Aviro (Sp25): aviro.ai
- MangoDesk (S25): mangodesk.com
- Halluminate (S25): halluminate.ai
- Polymath (W26): polymathlabs.ai
- EdotEnv (S26): edotenv.com
- Standard Machines (S26): standardmachines.com
- Evident Machines (F26): evidentmachines.com
- Kimpton (Sp26): kimpton.ai
- Ooak Data (S26): ooakdata.com
- Olam Labs (S26): olamlabs.ai
- Petrarch (S26): petrarch.co
- Sciloop (F25): sciloop.dev

**RL-as-a-service and post-training platforms**
- RunRL (Sp25): runrl.com
- Osmosis (W25): osmosis.ai
- Ashr (W26): ashr.io
- Hopper (F26): withhopper.com
- Experiential Labs (S26): experientiallabs.ai
- Unsloth (S24): unsloth.ai (open-source channel)

**Partners and channels**
- Prime Intellect (Environments Hub, `verifiers`)
- HUD
- Masterpiece (Sp26, masterpiecelabs.xyz): finances data vendors while they wait for lab acceptance

**Competitors to watch**
- Tokenless (S26), Fulcrum (S25), Rubric AI (W26)
- Invisible Technologies
- the academic tools in Appendix A

---

## Appendix C: glossary

- **RL environment:** a task plus an automatic grader that a model practices on during reinforcement learning.
- **Reward hacking:** a model obtaining reward by exploiting the grader instead of solving the task.
- **Grader:** the code that decides the reward (tests, checker, expected outputs, state checks).
- **Polygon (Codeforces):** a problem-preparation system. Setters write generators, validators and checkers, tag every solution with its expected verdict (OK, WA, TL, ML, RE…), and run "invocations" (every solution against every test) to prove the tests behave as intended.
- **Stress testing:** the competitive-programming practice of comparing a candidate against a trusted (often brute-force) solution on many generated inputs until they disagree.
- **Kill rate:** the share of verified-wrong candidates the grader rejects.
- **Survivor:** a verified-wrong candidate the grader accepts.
- **Distinguishing input:** an input on which the candidate's output differs from the reference's; the proof that a candidate is wrong.
- **Augmentation / fix set:** new tests that reject survivors, and the minimal such set.
