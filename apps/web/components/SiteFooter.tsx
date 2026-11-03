import Link from "next/link";
import { BRAND, FOOTER_SECTIONS } from "@/lib/brand";
import { LogoMark } from "./Logo";

export function SiteFooter() {
  const year = 2026; // Date.now() is avoided for deterministic builds; bump annually.
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div>
            <Link href="/" className="brand-mark" style={{ marginBottom: 12 }}>
              <LogoMark />
              {BRAND.productName}
            </Link>
            <p style={{ color: "var(--color-muted)", fontSize: 14, maxWidth: "32ch" }}>{BRAND.oneLiner}</p>
            <p style={{ marginTop: 12 }}>
              <a href={`mailto:${BRAND.contactEmail}`} className="mono" style={{ color: "var(--color-accent)" }}>
                {BRAND.contactEmail}
              </a>
            </p>
          </div>
          {FOOTER_SECTIONS.map((section) => (
            <div key={section.title}>
              <p className="foot-h">{section.title}</p>
              <ul>
                {section.links.map((link) => (
                  <li key={link.href}>
                    <Link href={link.href}>{link.label}</Link>
                  </li>
                ))}
                {section.title === "Company" && BRAND.showRepoLink && (
                  <li>
                    <a href={BRAND.repoUrl}>GitHub</a>
                  </li>
                )}
              </ul>
            </div>
          ))}
        </div>
        <div className="footer-bottom">
          <span>
            © {year} {BRAND.productName}
          </span>
          <span className="mono">Engine open-source under Apache-2.0</span>
        </div>
      </div>
    </footer>
  );
}
