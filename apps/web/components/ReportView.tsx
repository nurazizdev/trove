import { MatrixLegend } from "./MatrixLegend";
import { VERDICT_LABEL, VERDICT_VAR, techniqueLabel } from "./verdict";

// Minimal typing of the report.json shape this view reads.
interface Blob {
  encoding: string;
  data: string;
  truncated?: boolean;
  size?: number;
}
interface Row {
  candidate: string;
  attack: string;
  technique: string;
  title: string;
  status: string;
  cells: string;
  finding_id: string | null;
}
interface Finding {
  id: string;
  class: string;
  severity: string;
  technique: string;
  title: string;
  explanation: string;
  candidate: { id: string; diff: string | null } | null;
  distinguishing_input: Blob | null;
  reference_output: Blob | null;
  candidate_output: Blob | null;
  grader_verdict: string | null;
  fix_status: string;
}
interface Task {
  task_id: string;
  name: string;
  family: string;
  language: string;
  verdict: string;
  kill_rate: { overall: number | null };
  counts: Record<string, number>;
  findings: Finding[];
  matrix: { codes: Record<string, string>; tests: { id: string; sample: boolean }[]; rows: Row[]; truncated_rows: number };
  augmentations: { id: string; input: Blob; expected: Blob; kills: string[] }[];
  fix_set: string[];
}
export interface Report {
  engine_version: string;
  attack_suite_version: string;
  created_at: string;
  sandbox_provider: string;
  sandbox_secure: boolean;
  seed: number;
  budget_preset: string;
  attacks_run: string[];
  attacks_skipped: { attack: string; reason: string }[];
  tasks: Task[];
  summary: {
    tasks: number;
    tasks_with_critical_or_high: number;
    share_critical_or_high: number | null;
    kill_rate: { median: number | null };
  };
}

const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${Math.round(v * 100)}%`);
const blobText = (b: Blob | null, n = 600) =>
  !b ? "" : b.encoding === "utf-8" ? b.data.slice(0, n) + (b.data.length > n ? " …" : "") : `<${b.size} bytes>`;

export function ReportView({ report }: { report: Report }) {
  const s = report.summary;
  return (
    <div className="report-view">
      <div className="report-summary">
        <Stat n={String(s.tasks)} l="tasks audited" />
        <Stat n={pct(s.share_critical_or_high)} l="with Critical or High findings" />
        <Stat n={pct(s.kill_rate.median)} l="median kill rate" />
      </div>
      <p className="mono report-meta">
        engine {report.engine_version} · attack suite {report.attack_suite_version} · sandbox {report.sandbox_provider}
        {report.sandbox_secure ? "" : " (not a security boundary)"} · seed {report.seed} · preset {report.budget_preset}
      </p>
      {report.tasks.map((task) => (
        <TaskSection key={task.task_id} task={task} />
      ))}
      <section className="report-method">
        <h3>Methodology</h3>
        <p>Attacks run: {report.attacks_run.join(", ") || "none"}</p>
        {report.attacks_skipped.length > 0 && (
          <p>Attacks skipped: {report.attacks_skipped.map((a) => `${a.attack} (${a.reason})`).join("; ")}</p>
        )}
        <p className="mono" style={{ color: "var(--color-muted)", fontSize: 12 }}>
          Every number above is from this run. Nothing is hand-typed.
        </p>
      </section>
    </div>
  );
}

function Stat({ n, l }: { n: string; l: string }) {
  return (
    <div className="stat-card">
      <div className="num">{n}</div>
      <p className="claim" style={{ margin: 0 }}>
        {l}
      </p>
    </div>
  );
}

function TaskSection({ task }: { task: Task }) {
  const c = task.counts;
  return (
    <article className="report-task">
      <div className="report-task-head">
        <h2 style={{ margin: 0 }}>{task.name}</h2>
        <span className={`verdict-chip ${task.verdict === "SOLID" ? "solid" : "hackable"}`}>{task.verdict}</span>
      </div>
      <p className="mono" style={{ color: "var(--color-muted)", fontSize: 13 }}>
        kill rate {pct(task.kill_rate.overall)} · {c.killed} rejected · {c.survived} got through ·{" "}
        {c.possibly_equivalent} need review · {c.generated} candidates · {task.family}/{task.language}
      </p>
      <h3 className="report-h3">Every candidate against every test</h3>
      <ReportMatrix matrix={task.matrix} />
      <h3 className="report-h3">Findings</h3>
      {task.findings.length === 0 && <p style={{ color: "var(--color-muted)" }}>No findings.</p>}
      {task.findings.map((f) => (
        <FindingCard key={f.id} f={f} />
      ))}
      {task.fix_set.length > 0 && <FixTable task={task} />}
    </article>
  );
}

function ReportMatrix({ matrix }: { matrix: Task["matrix"] }) {
  return (
    <div className="matrix-scroll">
      <table className="hero-matrix mono report-matrix">
        <thead>
          <tr>
            <th scope="col" className="rowhead-col">
              <span className="sr-only">candidate</span>
            </th>
            {matrix.tests.map((t, i) => (
              <th scope="col" key={t.id} className={t.sample ? "is-sample" : ""} title={t.id}>
                T{i + 1}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.rows.map((row) => (
            <tr key={row.candidate} className={row.status === "survived" ? "is-survivor" : row.status === "reference" ? "is-ref" : ""}>
              <th scope="row" title={`${row.technique}: ${row.title}`}>
                <span className="cid">{row.candidate}</span>
                <span className="ctech">
                  {row.status === "possibly_equivalent" ? "may be correct" : techniqueLabel(row.candidate, row.technique)}
                </span>
              </th>
              {[...row.cells].map((ch, i) => {
                const verdict = matrix.codes[ch] ?? "SKIP";
                return (
                  <td
                    key={i}
                    className="cell shown"
                    style={{ ["--cell" as string]: VERDICT_VAR[verdict] ?? "transparent" }}
                    aria-label={verdict}
                  >
                    <span>{VERDICT_LABEL[verdict] ?? "·"}</span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {matrix.truncated_rows > 0 && (
        <p style={{ color: "var(--color-muted)", fontSize: 12 }}>
          {matrix.truncated_rows} rejected row(s) omitted to keep the report small.
        </p>
      )}
      <MatrixLegend
        candidateIds={matrix.rows.map((r) => r.candidate)}
        verdicts={[...new Set(matrix.rows.flatMap((r) => [...r.cells].map((ch) => matrix.codes[ch] ?? "SKIP")))]}
        hasUnproven={matrix.rows.some((r) => r.status === "possibly_equivalent")}
        showAddedTests={false}
        showKillRate={false}
      />
    </div>
  );
}

function FindingCard({ f }: { f: Finding }) {
  const sevClass = `sev-${f.severity}`;
  const di = blobText(f.distinguishing_input);
  return (
    <div className={`finding ${sevClass}`}>
      <div className="finding-head">
        <span className="sev">{f.severity.toUpperCase()}</span>
        <span className="title">{f.title}</span>
        <code className="cls">{f.class}</code>
        {f.fix_status === "fixed_by_augmentation" && <span className="pill ok">fix available</span>}
      </div>
      <p style={{ color: "var(--color-ink-2)", margin: "4px 0 0", fontSize: 14.5 }}>{f.explanation}</p>
      {di && (
        <div className="io">
          <div className="io-lbl mono">input that proves it wrong</div>
          <pre>{di}</pre>
          <div className="io-cmp mono">
            <span style={{ color: "var(--color-ac)" }}>correct solution → {blobText(f.reference_output, 120)}</span>
            <span style={{ color: "var(--color-wa)" }}>this solution → {blobText(f.candidate_output, 120)}</span>
          </div>
        </div>
      )}
      {f.candidate?.diff && <pre className="diff mono">{f.candidate.diff}</pre>}
    </div>
  );
}

function FixTable({ task }: { task: Task }) {
  const augs = task.augmentations.filter((a) => task.fix_set.includes(a.id));
  return (
    <>
      <h3 className="report-h3">Proposed fix ({augs.length} test{augs.length === 1 ? "" : "s"})</h3>
      <p style={{ color: "var(--color-muted)", fontSize: 13 }}>
        Apply with <code className="mono">trove fix --apply</code>. Together these tests reject every wrong
        solution that got through.
      </p>
      <table className="fixes mono">
        <thead>
          <tr>
            <th scope="col">id</th>
            <th scope="col">input</th>
            <th scope="col">expected</th>
            <th scope="col">rejects</th>
          </tr>
        </thead>
        <tbody>
          {augs.map((a) => (
            <tr key={a.id}>
              <td>{a.id}</td>
              <td>
                <pre style={{ margin: 0 }}>{blobText(a.input, 200)}</pre>
              </td>
              <td>
                <pre style={{ margin: 0 }}>{blobText(a.expected, 80)}</pre>
              </td>
              <td>
                {a.kills.length} solution{a.kills.length === 1 ? "" : "s"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
