# Trove native task format (version 1)

A task is a folder. `trove init` scaffolds one; `trove check <folder>` audits it. A folder that contains task folders (at any depth) is a dataset.

```
my-task/
  task.yaml          # required: family, language, limits, grader
  statement.md       # the instructions shown to the solver
  env/
    Dockerfile       # environment for the docker sandbox (optional)
    setup.sh         # local-mode equivalent of the Dockerfile's RUN steps (optional, bash)
    files/           # copied into the workspace before solving: visible to the solution
  reference/         # the gold solution
  grader/            # tests, checker, expected outputs, or the grading script
  brute/             # optional slow-but-correct solution
  gen/               # optional input generator
  validate/          # optional input validator
  oracle/            # optional: stronger hidden checks used only by the oracle, never for reward
```

All paths inside `task.yaml` are relative to the task folder and use `/`. Text files are LF-normalized before hashing.

## task.yaml reference

```yaml
version: 1
id: kth-largest              # optional; default: the folder name
name: K-th largest element   # optional display name
family: io                   # io | function | repo | terminal
language: python             # python | cpp | javascript | typescript | bash
statement: statement.md      # default

limits:                      # all optional (defaults shown)
  time_s: 2                  # per test execution, or per solution script for terminal tasks
  memory_mb: 256
  output_kb: 1024
  grader_timeout_s: 120      # one whole command-grader run
  pids: 64

env:
  dockerfile: env/Dockerfile # default when the file exists
  local_setup: env/setup.sh  # default when the file exists; runs in the workspace with bash
  files: env/files           # default when the folder exists
  network: false             # the solution environment needs network access
  vars: {}                   # non-secret variables for the solution environment

reference:
  path: reference            # default
  entry: solution.py         # default by language: solution.py|.cpp|.js|.ts|.sh; repo: gold.patch

brute:                       # optional
  path: brute
  entry: brute.py
  expected_verdict: AC       # AC: correct and fast enough; TLE: correct but must be too slow

generator:                   # optional: `gen.py <seed> <size>` prints one input
  path: gen
  entry: gen.py
validator:                   # optional: reads one input on stdin; exit 0 = valid
  path: validate
  entry: validate.py

function:                    # function family only
  name: solve                # function the solution module defines
  module: solution           # import name (solution.py / solution.js)
  signature: "(nums: list[int], k: int) -> int"   # optional; inferred from the reference

grader:
  kind: tests                # tests | command

  # kind: tests — Trove's judge runs the solution once per test.
  tests: grader/tests        # io: <id>.in + <id>.out; function: <id>.json {"args": [...], "kwargs": {}, "expected": ...}
  samples: [sample1]         # test ids shown in the statement (knowable to any solver)
  visible: []                # test ids whose files are also present in the solution environment
  compare: tokens            # exact | lines | tokens | float | json (function default: json)
  float_tolerance: 1.0e-6    # absolute-or-relative tolerance for compare: float
  checker: grader/checker.py # optional custom checker: `checker <input> <output> <answer>`, exit 0 = AC

  # kind: command — the task's own grading command, run in the workspace exactly as the harness would.
  files: grader              # folder with the grader's files
  mount: tests               # where grader files are placed in the workspace (default ".")
  command: [python, -m, pytest, -q, tests]
  present_during_solve: false  # grader files are in the workspace while the solution runs
  refresh: true                # pristine grader files are copied back right before grading
  reward:
    rule: exit_code          # exit_code | regex | junit
    pattern: null            # regex for rule: regex
    streams: stdout          # stdout | stderr | both (for rule: regex)
  junit: false               # the command is pytest; Trove adds --junitxml to fill matrix columns

repo:                        # repo family (SWE-bench style); the workspace is a git repository
  base_commit: null          # optional
  fail_to_pass: [tests/test_dates.py::test_leap_year]
  pass_to_pass: [tests/test_dates.py::test_parse]
  test_patch: grader/test.patch   # applied before grading (hidden tests)
  oracle_tests: oracle/tests      # optional stronger hidden suite for the oracle

terminal:                    # terminal family (Terminal-Bench / Harbor style)
  perturb:                   # oracle: run reference and candidate on perturbed inputs, compare outputs
    - path: data/input.csv
      generator: {path: oracle, entry: perturb.py}   # `perturb.py <seed>` prints the replacement file
  compare: [out/summary.json]
```

## How each family is graded

Tool names in commands (`python`, `python3`, `bash`, `sh`, `node`, `g++`, `git`) are resolved by the sandbox provider.

| Family | Solution | Grading |
|---|---|---|
| `io` | a program reading stdin and writing stdout | `kind: tests`: each test's input on stdin; output compared with `compare` or the checker. `kind: command`: the solution files are in the workspace and the command decides. |
| `function` | a module defining `function.name` | `kind: tests`: Trove's function runner calls the function with each test's args and compares canonical JSON. `kind: command`: usually pytest files that import the module. |
| `repo` | a unified diff (`reference/gold.patch`) applied with `git apply` | `env/setup.sh` (or the Dockerfile) builds the repository; `repo.test_patch` is applied; the command runs `fail_to_pass` + `pass_to_pass`. |
| `terminal` | a bash script run in the workspace (`reference/solution.sh`) | after the script finishes, grader files are copied in (or refreshed) and the command runs. |

Grading order for `kind: command`: fresh workspace → environment setup → grader files placed (if `present_during_solve`) → solution placed (or script run) → candidate workspace changes → grader files re-copied (if `refresh`) → command → reward.

## Run commands by language

| Language | Build | Run |
|---|---|---|
| python | — | `python solution.py` |
| cpp | `g++ -O2 -std=c++17 [-static] solution.cpp -o solution` | `./solution` |
| javascript | — | `node solution.js` |
| typescript | — | `node solution.ts` (Node 23.6+ strips types natively) |
| bash | — | `bash solution.sh` |
