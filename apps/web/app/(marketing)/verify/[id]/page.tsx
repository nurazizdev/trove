import type { Metadata } from "next";
import Link from "next/link";
import { verifyCertificate } from "@/lib/server/verify-cert";
import { loadCertificate, publishedKeys } from "@/lib/server/certs";

export const metadata: Metadata = {
  title: "Verify certificate",
  description: "Verify a Trove integrity certificate.",
  robots: { index: false },
};

export default async function VerifyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const cert = await loadCertificate(id);
  const keys = await publishedKeys();
  const result = cert ? verifyCertificate(cert, keys.keys?.[0]) : null;
  const p = cert?.payload as Record<string, unknown> | undefined;
  const scope = (p?.scope ?? {}) as { tested?: string[]; not_tested?: string[]; preset?: string };
  const resObj = (p?.result ?? {}) as {
    median_kill_rate?: number | null;
    share_critical_or_high?: number | null;
    tasks?: number;
    verdicts?: Record<string, number>;
  };
  const verdict = Object.keys(resObj.verdicts ?? {})[0];

  return (
    <section className="band">
      <div className="container prose" style={{ maxWidth: "72ch" }}>
        <p className="kicker">Certificate</p>
        <h1 style={{ fontSize: 32 }}>Verify</h1>
        {!cert && (
          <div className="draft-banner">
            No certificate with id <code>{id}</code> is published here. Issue one with{" "}
            <code>trove certify</code> (it is written to the local store), or try the sample at{" "}
            <Link href="/verify/cert_demo_countgreater">/verify/cert_demo_countgreater</Link>.
          </div>
        )}
        {cert && result && (
          <>
            <div
              className="form-success"
              style={{
                background: result.valid
                  ? "color-mix(in srgb, var(--color-ac) 10%, transparent)"
                  : "color-mix(in srgb, var(--color-wa) 10%, transparent)",
                borderColor: result.valid
                  ? "color-mix(in srgb, var(--color-ac) 40%, transparent)"
                  : "color-mix(in srgb, var(--color-wa) 40%, transparent)",
              }}
            >
              <strong style={{ color: result.valid ? "var(--color-ac)" : "var(--color-wa)" }}>
                {result.valid ? "✓ Signature valid" : `✗ ${result.reason}`}
              </strong>
              <p style={{ margin: "8px 0 0", color: "var(--color-ink-2)" }}>
                Ed25519 signature checked against the published key at <code>/.well-known/trove-keys.json</code>.
                The certificate attests only to what was tested and never reveals task contents.
              </p>
            </div>
            <h2>Result</h2>
            <ul>
              <li>
                Verdict: <strong>{verdict ?? "—"}</strong> · median kill rate {pct(resObj.median_kill_rate)} ·
                {" "}
                {resObj.tasks} task{resObj.tasks === 1 ? "" : "s"}, {pct(resObj.share_critical_or_high)} with
                Critical/High findings
              </li>
              <li>Public id: <code>{String(p?.public_id)}</code></li>
              <li>
                Engine {String(p?.engine_version)} · attack suite {String(p?.attack_suite_version)} · preset{" "}
                {scope.preset}
              </li>
              <li>Issued {String(p?.issued_at).slice(0, 10)} · expires {String(p?.expires_at).slice(0, 10)}</li>
              <li>
                Sandbox: <code>{String(p?.sandbox_provider)}</code>
                {p?.sandbox_secure ? "" : " (not a security boundary)"}
              </li>
            </ul>
            <h3>Tested</h3>
            <p>{(scope.tested ?? []).join(", ") || "—"}</p>
            {scope.not_tested && scope.not_tested.length > 0 && (
              <>
                <h3>Not tested</h3>
                <ul>
                  {scope.not_tested.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              </>
            )}
            <p style={{ marginTop: 20 }}>
              {/* eslint-disable-next-line @next/next/no-img-element -- an SVG badge served from a route */}
              <img src={`/badge/${encodeURIComponent(id)}`} alt={`Trove certificate: ${verdict ?? "audited"}`} height={20} />
            </p>
          </>
        )}
        <p style={{ marginTop: 24 }}>
          <Link href="/report/sample" className="btn btn-ghost">
            See the sample report
          </Link>
        </p>
      </div>
    </section>
  );
}

function pct(v: number | null | undefined): string {
  return v == null ? "n/a" : `${Math.round(v * 100)}%`;
}
