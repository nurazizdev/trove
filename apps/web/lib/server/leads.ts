import { appendFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { dataDir } from "./paths";

export interface LeadInput {
  name?: string;
  email?: string;
  company?: string;
  builds?: string;
  tasksPerMonth?: string;
  formats?: string[];
  message?: string;
  website?: string; // honeypot
  source?: string;
}

export interface ValidatedLead {
  name: string;
  email: string;
  company: string;
  builds: string;
  tasksPerMonth: string;
  formats: string[];
  message: string;
  source: string;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateLead(input: LeadInput): { ok: true; lead: ValidatedLead } | { ok: false; error: string } {
  // Honeypot: a filled hidden field means a bot.
  if (input.website && input.website.trim() !== "") return { ok: false, error: "rejected" };
  const name = (input.name ?? "").trim();
  const email = (input.email ?? "").trim();
  if (name.length < 1 || name.length > 200) return { ok: false, error: "A name is required." };
  if (!EMAIL_RE.test(email) || email.length > 320) return { ok: false, error: "A valid work email is required." };
  const clip = (v: string | undefined, n: number) => (v ?? "").toString().slice(0, n);
  return {
    ok: true,
    lead: {
      name,
      email,
      company: clip(input.company, 200),
      builds: clip(input.builds, 80),
      tasksPerMonth: clip(input.tasksPerMonth, 40),
      formats: Array.isArray(input.formats) ? input.formats.slice(0, 10).map((f) => String(f).slice(0, 60)) : [],
      message: clip(input.message, 4000),
      source: clip(input.source, 80) || "web",
    },
  };
}

// Tiny in-memory rate limit per IP (best-effort; production uses the DB-backed limiter).
const hits = new Map<string, { count: number; reset: number }>();

export function rateLimit(ip: string, limit = 5, windowMs = 60_000): boolean {
  const now = Date.now();
  const entry = hits.get(ip);
  if (!entry || now > entry.reset) {
    hits.set(ip, { count: 1, reset: now + windowMs });
    return true;
  }
  entry.count += 1;
  return entry.count <= limit;
}

/** Persist a lead. Phase 4 replaces this with the `leads` table; locally it appends to a JSONL. */
export async function storeLead(lead: ValidatedLead, stamp: string): Promise<void> {
  const dir = dataDir();
  await mkdir(dir, { recursive: true });
  await appendFile(path.join(dir, "leads.jsonl"), JSON.stringify({ ...lead, created_at: stamp }) + "\n", "utf8");
}
