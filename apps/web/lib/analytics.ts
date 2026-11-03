// Analytics events. No-ops unless NEXT_PUBLIC_ANALYTICS_PROVIDER is configured (cookie-less).
// Events: CTA clicks, form start/submit, sample report opens, quickstart copy.
type EventName =
  | "cta_click"
  | "form_start"
  | "form_submit"
  | "sample_report_open"
  | "quickstart_copy";

export function track(event: EventName, props?: Record<string, string | number>): void {
  const provider = process.env.NEXT_PUBLIC_ANALYTICS_PROVIDER;
  if (!provider || typeof window === "undefined") return;
  try {
    if (provider === "plausible") {
      const w = window as unknown as { plausible?: (e: string, o?: { props?: Record<string, unknown> }) => void };
      w.plausible?.(event, props ? { props } : undefined);
    } else if (provider === "posthog") {
      const w = window as unknown as { posthog?: { capture?: (e: string, p?: Record<string, unknown>) => void } };
      w.posthog?.capture?.(event, props);
    }
  } catch {
    // Analytics must never break the page.
  }
}
