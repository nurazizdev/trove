import type { Metadata } from "next";
import type { ReactNode } from "react";
import { BRAND } from "@trove/brand";
import { display, mono, sans } from "@/lib/fonts";
import { siteUrl } from "@/lib/site";
import { Analytics } from "@/components/Analytics";
import "./globals.css";
import "./sections.css";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  title: {
    default: `${BRAND.productName} — ${BRAND.eyebrow}`,
    template: `%s — ${BRAND.productName}`,
  },
  description: BRAND.oneLiner,
  applicationName: BRAND.productName,
  keywords: [
    "RL environments",
    "reward hacking",
    "test integrity",
    "grader verification",
    "mutation testing",
    "AI training data",
    "evals",
  ],
  openGraph: {
    type: "website",
    siteName: BRAND.productName,
    title: `${BRAND.productName} — ${BRAND.eyebrow}`,
    description: BRAND.oneLiner,
    url: siteUrl(),
  },
  twitter: {
    card: "summary_large_image",
    title: `${BRAND.productName} — ${BRAND.eyebrow}`,
    description: BRAND.oneLiner,
  },
  robots: { index: true, follow: true },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <body>
        <a href="#main" className="sr-only">
          Skip to content
        </a>
        {children}
        <Analytics />
      </body>
    </html>
  );
}
