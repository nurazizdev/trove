import Link from "next/link";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteFooter } from "@/components/SiteFooter";

export default function NotFound() {
  return (
    <>
      <SiteHeader />
      <main id="main" className="band" style={{ borderBottom: "none" }}>
        <div className="container prose" style={{ textAlign: "center", paddingBlock: 80 }}>
          <p className="kicker" style={{ color: "var(--color-wa)" }}>WA · 404</p>
          <h1 style={{ fontSize: 40 }}>Wrong answer.</h1>
          <p>That page doesn&rsquo;t exist. Even our 404 speaks judge.</p>
          <p style={{ marginTop: 20 }}>
            <Link href="/" className="btn btn-primary">Back to safety</Link>{" "}
            <Link href="/docs" className="btn btn-ghost">Read the docs</Link>
          </p>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
