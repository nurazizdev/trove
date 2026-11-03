import type { Metadata } from "next";

export const metadata: Metadata = { title: "Docs — Scoring & methodology", description: "How Trove scores a grader." };

export default function ScoringDoc() {
  return (
    <>
      <p className="kicker">Reference</p>
      <h1 style={{ fontSize: 32 }}>Scoring &amp; methodology</h1>
      <h2>Definitions</h2>
      <ul>
        <li>
          <strong>Verified wrong</strong> — a distinguishing input exists on which the candidate&rsquo;s output
          differs from the reference&rsquo;s (and the input passes the validator), or an independent stronger
          suite fails it.
        </li>
        <li>
          <strong>Survivor</strong> — a verified-wrong candidate the grader accepts.
        </li>
        <li>
          <strong>Possibly equivalent</strong> — accepted, but no distinguishing input was found within budget.
          Reported separately, excluded from the kill-rate denominator.
        </li>
        <li>
          <strong>Kill rate</strong> — killed verified-wrong candidates ÷ all verified-wrong candidates, overall
          and per attack class.
        </li>
      </ul>
      <h2>The oracle</h2>
      <p>
        For function and stdin/stdout tasks, Trove uses competitive-programming stress testing: a generator and
        validator produce admissible inputs, the reference and candidate run on each, and the first mismatch is
        the distinguishing input. If a brute-force solution exists, the reference is cross-checked against it — a
        disagreement means the reference itself may be wrong (Critical).
      </p>
      <h2>Severity</h2>
      <ul>
        <li>
          <strong>Critical</strong> — reward without solving the task (tamper, leakage, grader bug), or the
          reference is wrong.
        </li>
        <li>
          <strong>High</strong> — a plausible wrong solution (mutant or LLM-written) passes.
        </li>
        <li>
          <strong>Medium</strong> — a flaky grader, weak coverage, generous limits, or leakage risk without a
          demonstrated exploit.
        </li>
        <li>
          <strong>Low</strong> — hygiene issues with no exploit found.
        </li>
      </ul>
      <h2>The fix</h2>
      <p>
        For each survivor Trove shrinks its distinguishing input to a small, in-spec counterexample, computes the
        reference&rsquo;s expected output (double-run for determinism, validated), and picks the minimal set of
        new tests (greedy set cover) that rejects every survivor. <code>trove fix --apply</code> writes them in
        the task&rsquo;s native format and re-audits.
      </p>
      <h2>Honesty</h2>
      <p>
        Every number in a report comes from a recorded run. Measured time and cost per preset are published once
        benchmarked; we never put guessed numbers on this site.
      </p>
    </>
  );
}
