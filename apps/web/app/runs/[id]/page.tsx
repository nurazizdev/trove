import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { findingsForRun, getRun } from "@/lib/server/runs";

export const metadata: Metadata = { title: "Run", robots: { index: false } };

const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function pct(x: number | null): string {
  return x === null ? "—" : `${Math.round(x * 100)}%`;
}

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
  // Dev-only until auth ships: 404 in production so no unauthenticated run data is exposed.
  if (process.env.NODE_ENV === "production") notFound();
  const { id } = await params;
  if (!uuidRe.test(id)) notFound();
  const run = await getRun(id);
  if (!run) notFound();

  const pending = run.status === "queued" || run.status === "running";
  const rows = run.status === "succeeded" ? await findingsForRun(id) : [];

  return (
    <section className="band">
      <div className="container prose" style={{ maxWidth: "72ch" }}>
        {/* Dev-only page: poll by reloading while the worker runs. */}
        {pending ? <meta httpEquiv="refresh" content="3" /> : null}
        <p className="kicker">Run</p>
        <h1 style={{ fontSize: 28 }}>
          {run.status === "succeeded" && run.verdict ? run.verdict : run.status}
        </h1>
        <p style={{ color: "var(--color-ink-2)" }}>
          <code>{run.id}</code> · preset {run.preset} · {run.sourceKind}
          {run.status === "succeeded" ? ` · kill rate ${pct(run.killRate)}` : ""}
        </p>

        {pending && (
          <div className="draft-banner">
            This run is <strong>{run.status}</strong>. The worker claims it with
            {" "}
            <code>FOR UPDATE SKIP LOCKED</code> and runs the engine; this page refreshes every few
            seconds.
          </div>
        )}

        {run.status === "blocked" && (
          <div className="draft-banner">
            Blocked: {run.error ?? "uploaded tasks are not run on the local provider."}
          </div>
        )}
        {run.status === "failed" && (
          <div className="draft-banner">Failed: {run.error ?? "see worker logs."}</div>
        )}

        {run.status === "succeeded" && (
          <>
            <h2>Findings ({rows.length})</h2>
            {rows.length === 0 ? (
              <p>No surviving wrong solutions — the grader rejected every attack.</p>
            ) : (
              <ul>
                {rows.map((f) => (
                  <li key={f.id}>
                    <strong>{f.severity}</strong> · {f.attackClass}/{f.technique} — {f.title}
                    {f.distinguishingInput ? (
                      <>
                        {" "}
                        <span style={{ color: "var(--color-ink-2)" }}>
                          (distinguishing input: <code>{f.distinguishingInput}</code>)
                        </span>
                      </>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            {run.publicCertId && (
              <p>
                Signed certificate:{" "}
                <Link href={`/verify/${run.publicCertId}`}>/verify/{run.publicCertId}</Link>
              </p>
            )}
          </>
        )}
      </div>
    </section>
  );
}
