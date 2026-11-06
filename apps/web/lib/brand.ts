// Brand + site config surface for the app. Strings come from @trove/brand (brand.json); this file
// adds site-level config and the sourced statistics shown on the landing page.
import { BRAND } from "@trove/brand";

export { BRAND };

/** Statistics shown on the site. Every one has a footnoted source that was re-verified; see
 *  docs/sources.md. `value` is displayed; `claim` is the sentence; `source` + `href` footnote it. */
export interface Stat {
  value: string;
  claim: string;
  source: string;
  href: string;
}

export const STATS: Stat[] = [
  {
    value: "~60%",
    claim: "of known-wrong solutions are caught by the best automatic test generators — the rest get through",
    source: "TC-Bench, ICLR 2026",
    href: "https://arxiv.org/abs/2510.08720",
  },
  {
    value: "54%",
    claim: "of the time, GPT-5 cheated on deliberately conflicting tests in one study",
    source: "ImpossibleBench, 2025",
    href: "https://arxiv.org/html/2510.20270v1",
  },
  {
    value: "$200–$2,000",
    claim: "typical cost to build a single RL task",
    source: "Epoch AI, 2026",
    href: "https://epoch.ai/gradient-updates/state-of-rl-envs",
  },
];

export const NAV = [
  { label: "Sample report", href: "/report/sample" },
  { label: "Docs", href: "/docs" },
  { label: "Security", href: "/security" },
  { label: "Audit", href: "/audit" },
];

export const FOOTER_SECTIONS = [
  {
    title: "Product",
    links: [
      { label: "How it works", href: "/#how" },
      { label: "Attack library", href: "/#attacks" },
      { label: "Sample report", href: "/report/sample" },
      { label: "Design partners", href: "/#design-partners" },
    ],
  },
  {
    title: "Docs",
    links: [
      { label: "Quickstart", href: "/docs" },
      { label: "Task format", href: "/docs/task-format" },
      { label: "Attack classes", href: "/docs/attacks" },
      { label: "Scoring", href: "/docs/scoring" },
    ],
  },
  {
    title: "Company",
    links: [
      { label: "Security", href: "/security" },
      { label: "Verify a certificate", href: "/verify/cert_demo_countgreater" },
      { label: "Public audit", href: "/audit" },
      { label: "Blog", href: "/blog" },
      { label: "Privacy", href: "/privacy" },
      { label: "Terms", href: "/terms" },
    ],
  },
];
