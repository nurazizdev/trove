import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Public audit",
  description: "An in-progress, responsible audit of open RL environments and datasets.",
};

const SHOW_RESULTS = process.env.NEXT_PUBLIC_SHOW_AUDIT_RESULTS === "true";

export default function Audit() {
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Public audit</p>
        <h1 style={{ fontSize: 34 }}>Auditing open environments, responsibly.</h1>
        <p>
          Trove is running a reproducible audit of open RL environments and coding datasets — a sample of
          community environments, an open competitive-programming dataset with known-incorrect solutions, and a
          set of open terminal and SWE-style tasks.
        </p>
        <h2>Methodology</h2>
        <ul>
          <li>Pinned sources, a fixed seed and a recorded preset, so every number reproduces from a clean checkout.</li>
          <li>Share of tasks with Critical or High findings, with 95% confidence intervals.</li>
          <li>Kill-rate distribution, an exploit taxonomy, and before/after auto-fix numbers.</li>
          <li>Recall is measured against datasets that ship known-incorrect solutions.</li>
        </ul>
        <h2>Disclosure first</h2>
        <p>
          We follow responsible disclosure: maintainers are contacted and given a window before anything is
          published. Results and specific exploits stay private until then.
        </p>
        {SHOW_RESULTS ? (
          <div className="draft-banner">Audit results are enabled on this deployment.</div>
        ) : (
          <div className="draft-banner">
            <strong>In progress.</strong> Results will appear here after responsible disclosure is complete. Want
            your environment audited early and privately?{" "}
            <Link href="/#design-partners">Become a design partner.</Link>
          </div>
        )}
      </div>
    </section>
  );
}
