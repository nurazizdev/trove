import type { NextConfig } from "next";

const isProd = process.env.NODE_ENV === "production";

// Allow the cookie-less analytics / error hosts only when they are actually configured, so the CSP
// stays tight by default but does not block Plausible / PostHog / Sentry once their env vars are set.
function hostOf(url: string | undefined): string {
  try {
    return url ? new URL(url).origin : "";
  } catch {
    return "";
  }
}
const analyticsProvider = process.env.NEXT_PUBLIC_ANALYTICS_PROVIDER;
const extraScript: string[] = [];
const extraConnect: string[] = [];
if (analyticsProvider === "plausible") {
  extraScript.push(hostOf(process.env.NEXT_PUBLIC_ANALYTICS_PLAUSIBLE_SRC) || "https://plausible.io");
  extraConnect.push("https://plausible.io");
} else if (analyticsProvider === "posthog") {
  const ph = hostOf(process.env.NEXT_PUBLIC_ANALYTICS_POSTHOG_HOST) || "https://us.i.posthog.com";
  extraScript.push(ph);
  extraConnect.push(ph);
}
if (process.env.NEXT_PUBLIC_SENTRY_DSN) {
  const s = hostOf(process.env.NEXT_PUBLIC_SENTRY_DSN);
  if (s) extraConnect.push(s);
}

// A static CSP (no per-request nonce) so pages stay statically rendered. 'unsafe-inline' is required
// for Next's inline hydration scripts and our JSON-LD / inline styles; a nonce CSP would force every
// page dynamic. Tightened elsewhere: no object/frame ancestors, images/fonts from self + data:.
const csp = [
  "default-src 'self'",
  "base-uri 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "style-src 'self' 'unsafe-inline'",
  `script-src 'self' 'unsafe-inline'${isProd ? "" : " 'unsafe-eval'"} ${extraScript.join(" ")}`.trim(),
  `connect-src 'self' ${extraConnect.join(" ")}`.trim(),
  isProd ? "upgrade-insecure-requests" : "",
]
  .filter(Boolean)
  .join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), interest-cohort=()" },
  ...(isProd ? [{ key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" }] : []),
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  transpilePackages: ["@trove/brand", "@trove/report-ui"],
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
