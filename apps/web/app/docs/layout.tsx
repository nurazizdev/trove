import type { ReactNode } from "react";
import Link from "next/link";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";

const NAV = [
  {
    group: "Start",
    links: [
      { label: "Quickstart", href: "/docs" },
      { label: "Task format", href: "/docs/task-format" },
    ],
  },
  {
    group: "Reference",
    links: [
      { label: "Attack classes", href: "/docs/attacks" },
      { label: "Scoring & methodology", href: "/docs/scoring" },
      { label: "CLI", href: "/docs/cli" },
      { label: "Security model", href: "/security" },
    ],
  },
];

export default function DocsLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteHeader />
      <main id="main" className="band" style={{ borderBottom: "none" }}>
        <div className="container docs-layout">
          <nav className="docs-nav" aria-label="Docs">
            {NAV.map((g) => (
              <div key={g.group}>
                <div className="grp">{g.group}</div>
                {g.links.map((l) => (
                  <Link key={l.href} href={l.href}>
                    {l.label}
                  </Link>
                ))}
              </div>
            ))}
          </nav>
          <article className="prose">{children}</article>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
