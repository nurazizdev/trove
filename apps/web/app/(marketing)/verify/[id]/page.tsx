import type { Metadata } from "next";
import Link from "next/link";
import { verifyCertificate, type Certificate, type CertJwk } from "@/lib/server/verify-cert";
import demoCert from "@/lib/demo/certificate.json";
import keys from "@/lib/demo/trove-keys.json";

export const metadata: Metadata = {
  title: "Verify certificate",
  description: "Verify a Trove integrity certificate.",
  robots: { index: false },
};

// The certificate store is the hosted platform's database; this build ships the demo certificate so
// the verification flow is real. Any certificate can also be verified by pasting it (self-describing).
function lookup(id: string): Certificate | null {
  if (id === (demoCert as Certificate).payload.public_id) return demoCert as Certificate;
  return null;
}

export default async function VerifyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const cert = lookup(id);
  const trusted = (keys.keys?.[0] as CertJwk) ?? undefined;
  const result = cert ? verifyCertificate(cert, trusted) : null;
  const p = cert?.payload as Record<string, unknown> | undefined;
  const scope = (p?.scope ?? {}) as { tested?: string[]; not_tested?: string[]; preset?: string };
  const resObj = (p?.result ?? {}) as { median_kill_rate?: number | null; share_critical_or_high?: number | null; tasks?: number };

  return (
    <section className="band">
      <div className="container prose" style={{ maxWidth: "72ch" }}>
        <p className="kicker">Certificate</p>
        <h1 style={{ fontSize: 32 }}>Verify</h1>
        {!cert && (
          <div className="draft-banner">
            No certificate with id <code>{id}</code> is published here. A real deployment looks it up in the
            hosted platform; this build ships the demo certificate (<code>cert_demo_countgreater</code>).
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
                The certificate attests only to what was tested; it never reveals task contents.
              </p>
            </div>
            <h2>Scope</h2>
            <ul>
              <li>Public id: <code>{String(p?.public_id)}</code></li>
              <li>Engine {String(p?.engine_version)} · attack suite {String(p?.attack_suite_version)} · preset {scope.preset}</li>
              <li>Issued {String(p?.issued_at).slice(0, 10)} · expires {String(p?.expires_at).slice(0, 10)}</li>
              <li>Sandbox: <code>{String(p?.sandbox_provider)}</code>{p?.sandbox_secure ? "" : " (not a security boundary)"}</li>
              <li>Tasks: {resObj.tasks} · median kill rate {pct(resObj.median_kill_rate)} · with Critical/High {pct(resObj.share_critical_or_high)}</li>
            </ul>
            <h3>Tested</h3>
            <p>{(scope.tested ?? []).join(", ") || "—"}</p>
            {scope.not_tested && scope.not_tested.length > 0 && (
              <>
                <h3>Not tested</h3>
                <ul>{scope.not_tested.map((n) => <li key={n}>{n}</li>)}</ul>
              </>
            )}
            <p style={{ marginTop: 20 }}>
              {/* eslint-disable-next-line @next/next/no-img-element -- an SVG badge served from a route; next/image adds nothing */}
              <img src={`/badge/${encodeURIComponent(id)}`} alt="Trove certificate badge" height={20} />
            </p>
          </>
        )}
        <p style={{ marginTop: 24 }}>
          <Link href="/report/sample" className="btn btn-ghost">See the sample report</Link>
        </p>
      </div>
    </section>
  );
}

function pct(v: number | null | undefined): string {
  return v == null ? "n/a" : `${Math.round(v * 100)}%`;
}
