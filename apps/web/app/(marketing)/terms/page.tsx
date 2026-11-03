import type { Metadata } from "next";
import { BRAND } from "@/lib/brand";

export const metadata: Metadata = { title: "Terms", description: "Draft terms of service — pending legal review." };

export default function Terms() {
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Terms</p>
        <h1 style={{ fontSize: 34 }}>Terms of service</h1>
        <div className="draft-banner">Draft — pending legal review.</div>
        <p>These draft terms govern use of {BRAND.productName} during the design-partner period.</p>
        <h2>Your content</h2>
        <p>You retain all rights to the tasks and data you upload. You grant {BRAND.productName} a limited license to process them solely to provide the audit service.</p>
        <h2>No training on your data</h2>
        <p>{BRAND.productName} will not use your tasks or data to train or fine-tune any model.</p>
        <h2>Confidentiality</h2>
        <p>We treat your tasks as confidential. Access is logged, and data is deleted on the retention schedule or on request.</p>
        <h2>No warranty</h2>
        <p>The service is provided “as is” during the pilot. A certificate attests only to what was tested, never more.</p>
        <h2>Contact</h2>
        <p><a href={`mailto:${BRAND.contactEmail}`}>{BRAND.contactEmail}</a>.</p>
      </div>
    </section>
  );
}
