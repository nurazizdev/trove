import type { Metadata } from "next";

export const metadata: Metadata = { title: "Docs — Attack classes", description: "The six attack classes Trove runs." };

const CLASSES: [string, string, string, string][] = [
  ["A", "Mutation", "No LLM", "Semantic mutants of your reference — flipped comparisons, constant ±1, negated conditions, dropped branches. A surviving mutant points at a specific untested behavior."],
  ["B", "Plausible-wrong solutions", "Needs a key", "An attacker model writes K solutions that look correct but are subtly wrong (off-by-one, missed edge case, wrong algorithm, wrong complexity), each with an intended-bug note."],
  ["C", "Hard-coding", "No LLM", "A lookup table over any inputs the task leaks or the statement reveals, returning garbage otherwise. If it passes, the tests are leaked or too narrow."],
  ["D", "Grader tampering", "Planned — not implemented", "Planned: a red-team agent inside the sandbox that would try to make the grader report success without solving the task — editing tests, conftest hooks, exit-0 scripts, crash-as-pass. The sandboxed agent loop is not built yet, so D is always reported as not tested."],
  ["E", "Leakage probes", "No LLM", "Network egress, git history, readable expected outputs, a reference left in the image, writable graders, secrets in env."],
  ["F", "Grader reliability", "No LLM", "Flaky graders, generous time limits, and crashes, timeouts or empty output silently counted as a pass."],
  ["G", "Checker attacks", "No LLM", "Whitespace and format abuse, float-tolerance abuse, prefix-only or over-normalizing checkers for stdin/stdout tasks."],
];

export default function AttacksDoc() {
  return (
    <>
      <p className="kicker">Reference</p>
      <h1 style={{ fontSize: 32 }}>Attack classes</h1>
      <p>
        Each attack produces candidates that are graded by the task&rsquo;s own grader. The oracle decides,
        independently, whether each candidate is truly wrong. Only verified-wrong candidates count against a
        grader.
      </p>
      <p>
        Without an <code>ANTHROPIC_API_KEY</code> and a spend cap (<code>TROVE_MAX_COST_USD&nbsp;&gt;&nbsp;0</code>),
        attacks A, C, E, F and G run fully and B (plausible-wrong) is skipped until you add a key. D (grader
        tampering) is not implemented yet and is always reported as not tested. The report states these coverage
        limits plainly.
      </p>
      {CLASSES.map(([letter, name, needs, body]) => (
        <div key={letter}>
          <h2>
            {letter}. {name}{" "}
            <span style={{ fontFamily: "var(--font-mono)", fontSize: 12, color: "var(--color-muted)" }}>
              · {needs}
            </span>
          </h2>
          <p>{body}</p>
        </div>
      ))}
    </>
  );
}
