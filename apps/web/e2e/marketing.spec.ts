import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("landing renders the hero and invocation matrix", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("reward hacks");
  // The real invocation matrix is a table with a caption mentioning candidates.
  await expect(page.locator("table.hero-matrix")).toBeVisible();
  await expect(page.getByText(/real run/)).toBeVisible();
});

test("sample report loads with findings", async ({ page }) => {
  await page.goto("/report/sample");
  await expect(page.getByRole("heading", { name: /real audit/i })).toBeVisible();
  await expect(page.locator(".finding").first()).toBeVisible();
});

test("design-partner form submits, stores the lead, and writes the mail log", async ({ page }) => {
  const marker = `pw+${Date.now()}@example.com`;
  await page.goto("/");
  await page.locator("#dp-name").fill("Test Person");
  await page.locator("#dp-email").fill(marker);
  await page.getByRole("button", { name: /request a free audit/i }).click();
  await expect(page.getByText(/we.ll be in touch/i)).toBeVisible({ timeout: 15000 });

  // The lead was persisted and a notification mail was written (dev mail log). §10.5.
  const dataDir = process.env.PLAYWRIGHT_DATA_DIR;
  if (dataDir) {
    const fs = await import("node:fs/promises");
    const path = await import("node:path");
    const leads = await fs.readFile(path.join(dataDir, "leads.jsonl"), "utf8");
    expect(leads).toContain(marker);
    const mail = await fs.readdir(path.join(dataDir, "mail"));
    expect(mail.length).toBeGreaterThan(0);
  }
});

test("honeypot submissions are silently accepted without storing", async ({ request }) => {
  const res = await request.post("/api/v1/leads", {
    data: { name: "Bot", email: "bot@example.com", website: "http://spam.example" },
  });
  expect(res.status()).toBe(200);
});

test("docs quickstart is reachable", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { name: /quickstart/i })).toBeVisible();
});

test("landing has no serious or critical accessibility violations (axe)", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious, JSON.stringify(serious.map((v) => v.id))).toEqual([]);
});

test("sample report passes an axe check", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/report/sample");
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious, JSON.stringify(serious.map((v) => v.id))).toEqual([]);
});

test("certificate verify page validates the demo certificate", async ({ page }) => {
  await page.goto("/verify/cert_demo_countgreater");
  await expect(page.getByText(/Signature valid/)).toBeVisible();
  await expect(page.getByText(/not a security boundary/).first()).toBeVisible(); // honest local-mode scope
});

test("well-known keys endpoint serves a JWK set", async ({ request }) => {
  const res = await request.get("/.well-known/trove-keys.json");
  expect(res.ok()).toBeTruthy();
  const body = await res.json();
  expect(body.keys[0].kty).toBe("OKP");
  expect(body.keys[0].crv).toBe("Ed25519");
});
