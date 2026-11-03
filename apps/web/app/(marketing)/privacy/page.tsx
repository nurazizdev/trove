import type { Metadata } from "next";
import { BRAND } from "@/lib/brand";

export const metadata: Metadata = { title: "Privacy", description: "Draft privacy policy — pending legal review." };

export default function Privacy() {
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Privacy</p>
        <h1 style={{ fontSize: 34 }}>Privacy policy</h1>
        <div className="draft-banner">Draft — pending legal review.</div>
        <p>This draft describes how {BRAND.productName} handles data. It is not yet legal advice or a binding policy.</p>
        <h2>What we collect</h2>
        <ul>
          <li>Account data you provide (name, work email, organization).</li>
          <li>Tasks and datasets you upload, solely to audit them for you.</li>
          <li>Operational logs and usage metrics tied to run IDs.</li>
        </ul>
        <h2>How we use it</h2>
        <ul>
          <li>To run audits and return reports and certificates to you.</li>
          <li><strong>We never use your tasks or data to train or fine-tune any model.</strong></li>
        </ul>
        <h2>Retention and deletion</h2>
        <p>Task archives and raw artifacts are deleted 30 days after a run by default; reports are retained. You can delete a project and all its data at any time.</p>
        <h2>Contact</h2>
        <p>Questions: <a href={`mailto:${BRAND.contactEmail}`}>{BRAND.contactEmail}</a>.</p>
      </div>
    </section>
  );
}
