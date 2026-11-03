import type { Metadata } from "next";

export const metadata: Metadata = { title: "Docs — Task format", description: "The native Trove task format." };

const LAYOUT = `my-task/
  task.yaml          family, language, limits, grader
  statement.md       the instructions
  env/               Dockerfile / setup.sh / files (the environment)
  reference/         the gold solution
  grader/            tests, a checker, or the grading command
  brute/             optional slow-but-correct solution
  gen/  validate/    optional input generator and validator`;

export default function TaskFormatDoc() {
  return (
    <>
      <p className="kicker">Start</p>
      <h1 style={{ fontSize: 32 }}>Task format</h1>
      <p>
        A task is a folder. <code>trove init</code> scaffolds one.
      </p>
      <pre>
        <code>{LAYOUT}</code>
      </pre>
      <p>
        Trove also imports competitive-programming datasets and Terminal-Bench / Harbor terminal tasks. It
        loads SWE-bench-style repo instances (grading support is expanding), and the Prime Intellect
        <code>verifiers</code> importer is experimental.
      </p>
      <h2>Families</h2>
      <ul>
        <li>
          <strong>io</strong> — a program reading stdin, writing stdout.
        </li>
        <li>
          <strong>function</strong> — a module defining a named function; tests are JSON args/expected.
        </li>
        <li>
          <strong>repo</strong> — a repository, base commit, gold patch and tests (SWE-bench style).
        </li>
        <li>
          <strong>terminal</strong> — a Dockerfile, instructions, a reference <code>solution.sh</code> and a test
          script.
        </li>
      </ul>
      <p>
        The full specification ships with the engine as <code>TASK_FORMAT.md</code>.
      </p>
    </>
  );
}
