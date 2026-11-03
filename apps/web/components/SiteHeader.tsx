import Link from "next/link";
import { BRAND, NAV } from "@/lib/brand";
import { LogoMark } from "./Logo";

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="container bar">
        <Link href="/" className="brand-mark" aria-label={`${BRAND.productName} home`}>
          <LogoMark />
          {BRAND.productName}
        </Link>
        <nav className="site-nav" aria-label="Primary">
          <span className="nav-links" style={{ display: "contents" }}>
            {NAV.map((item) => (
              <Link key={item.href} href={item.href}>
                {item.label}
              </Link>
            ))}
          </span>
          <Link href="/#design-partners" className="btn btn-primary">
            Get a free audit
          </Link>
        </nav>
      </div>
    </header>
  );
}
