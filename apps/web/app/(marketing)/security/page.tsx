import type { Metadata } from "next";
import { BRAND } from "@/lib/brand";

export const metadata: Metadata = {
  title: "Security",
  description: "How Trove isolates untrusted code and protects customer tasks.",
};

export default function Security() {
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Security</p>
        <h1 style={{ fontSize: 34 }}>Your tasks are your IP.</h1>
        <p>
          Trove executes untrusted code and runs adversarial agents, and it audits tasks that are often a
          lab’s confidential IP under NDA. Security is a product feature, not an afterthought.
        </p>

        <h2>Sandboxing</h2>
        <ul>
          <li>Every candidate is graded in a fresh, isolated sandbox — the way an RL harness would grade it.</li>
          <li>
            The secure default is a Docker sandbox with <code>--network none</code>, <code>--cap-drop ALL</code>,{" "}
            <code>no-new-privileges</code>, the default seccomp profile, a non-root user, a read-only root with a
            tmpfs workdir, and CPU, memory and process limits. gVisor (<code>runsc</code>) is used when available.
          </li>
          <li>
            A local development mode runs plain subprocesses with timeouts, output caps and a scrubbed
            environment. It is clearly labelled as <em>not</em> a security boundary, and it refuses to run
            anything but reviewed examples unless you pass an explicit flag.
          </li>
          <li>API keys never enter a sandbox. LLM calls happen in the orchestrator only.</li>
        </ul>

        <h2>Data handling (hosted platform)</h2>
        <p style={{ color: "var(--color-muted)", fontSize: 14 }}>
          These are the commitments the hosted platform is built to. The engine and CLI run entirely on your own
          machine and send nothing anywhere.
        </p>
        <ul>
          <li>Encryption in transit (TLS) and at rest, via the production database and object store.</li>
          <li>Tenant isolation: every access path is scoped to an organization, enforced in code and covered by tests.</li>
          <li>
            Retention: task archives and raw artifacts are deleted on a configurable schedule (30 days by default);
            reports are kept. Deleting a project removes its data.
          </li>
          <li>An audit log of access to task contents.</li>
          <li>
            <strong>Customer data is never used to train or fine-tune any model.</strong> This is written into the
            terms.
          </li>
        </ul>

        <h2>Practices (today)</h2>
        <ul>
          <li>Secrets live only in environment variables; nothing secret is committed, and every commit is scanned.</li>
          <li>Pinned dependencies, dependency and secret scanning in CI, and an SBOM for the CLI.</li>
          <li>SOC 2-ready habits (access reviews, change management via pull requests). We make no certification claims.</li>
        </ul>

        <h2>Disclosure</h2>
        <p>
          Found a security issue? Email{" "}
          <a href={`mailto:${BRAND.securityEmail}`}>{BRAND.securityEmail}</a>. A machine-readable contact is published
          at <code>/.well-known/security.txt</code>.
        </p>
      </div>
    </section>
  );
}
