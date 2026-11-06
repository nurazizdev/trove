import { VERDICT_LABEL, candidatePrefixes } from "./verdict";

/** Plain-language meaning of each verdict a cell can show. */
const VERDICT_MEANING: Record<string, string> = {
  AC: "passed the test",
  WA: "failed (wrong answer)",
  TLE: "too slow",
  MLE: "used too much memory",
  RE: "crashed",
  CE: "didn’t compile",
  TAMPER: "tampered with the grader",
  LEAK: "read leaked answers",
  SKIP: "not run",
};

/**
 * A "how to read this table" key for the invocation matrix, shared by the hero and the sample
 * report. Everything it lists is derived from the data shown, so it never explains a row type or
 * verdict that isn't on screen.
 */
export function MatrixLegend({
  candidateIds,
  verdicts,
  hasUnproven,
  showAddedTests,
  showKillRate,
}: {
  candidateIds: string[];
  verdicts: string[];
  hasUnproven: boolean;
  showAddedTests: boolean;
  showKillRate: boolean;
}) {
  const prefixes = candidatePrefixes(candidateIds.filter((id) => id !== "R"));
  const order = Object.keys(VERDICT_MEANING);
  const shownVerdicts = order.filter((v) => v !== "SKIP" && verdicts.includes(v));
  return (
    <dl className="matrix-legend">
      <div>
        <dt>Rows</dt>
        <dd>
          <strong>R</strong> = the task’s correct solution. The rest are wrong on purpose
          {prefixes.length > 0 && (
            <>
              :{" "}
              {prefixes.map((p, i) => (
                <span key={p.prefix}>
                  <strong>{p.prefix}</strong> = {p.meaning}
                  {i < prefixes.length - 1 ? "; " : ""}
                </span>
              ))}
            </>
          )}
          .{hasUnproven && " “May be correct” = not proven wrong, so not counted."}
        </dd>
      </div>
      <div>
        <dt>Columns</dt>
        <dd>
          <strong>T1, T2…</strong> = the task’s own tests.
          {showAddedTests && (
            <>
              {" "}
              <strong>+1, +2…</strong> = tests Trove added (shown after the fix).
            </>
          )}
        </dd>
      </div>
      <div>
        <dt>Cells</dt>
        <dd>
          {shownVerdicts.map((v, i) => (
            <span key={v}>
              <strong>{VERDICT_LABEL[v] ?? v}</strong> = {VERDICT_MEANING[v]}
              {i < shownVerdicts.length - 1 ? " · " : ""}
            </span>
          ))}
          . A wrong solution with <strong>AC</strong> in every column got through.
        </dd>
      </div>
      {showKillRate && (
        <div>
          <dt>Kill rate</dt>
          <dd>Share of proven-wrong solutions the tests reject. 100% = none get through.</dd>
        </div>
      )}
    </dl>
  );
}
