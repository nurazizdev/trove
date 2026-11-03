import path from "node:path";

import { desc, eq } from "drizzle-orm";

import { getDb } from "@/lib/db/client";
import { findings, organizations, projects, runs } from "@/lib/db/schema";

// Hosted-platform run helpers. Until auth ships (a later slice) these are used only by the dev-gated
// run API and run page, which 404 in production. Runs created here are always `bundled` first-party
// tasks resolved under the repo's examples/ directory — never arbitrary local paths.

const DEV_ORG = "org_dev";
const DEV_PROJECT = "prj_dev";

export async function ensureDevTenant(): Promise<{ orgId: string; projectId: string }> {
  const db = getDb();
  await db
    .insert(organizations)
    .values({ id: DEV_ORG, name: "Local dev", slug: "local-dev" })
    .onConflictDoNothing();
  await db
    .insert(projects)
    .values({ id: DEV_PROJECT, orgId: DEV_ORG, name: "Default", slug: "default" })
    .onConflictDoNothing();
  return { orgId: DEV_ORG, projectId: DEV_PROJECT };
}

/** Resolve a bundled task path, rejecting anything that escapes the repo's examples/ directory. */
export function resolveBundledTaskPath(input: string): string | null {
  const repoRoot = path.join(process.cwd(), "..", "..");
  const examplesRoot = path.resolve(repoRoot, "examples");
  const resolved = path.resolve(repoRoot, input);
  const rel = path.relative(examplesRoot, resolved);
  if (rel === "" || rel.startsWith("..") || path.isAbsolute(rel)) return null;
  return resolved;
}

export async function createBundledRun(taskPath: string, preset: string): Promise<string> {
  const { orgId, projectId } = await ensureDevTenant();
  const [row] = await getDb()
    .insert(runs)
    .values({ orgId, projectId, sourceKind: "bundled", taskPath, preset, seed: 7, status: "queued" })
    .returning({ id: runs.id });
  if (!row) throw new Error("run insert returned no row");
  return row.id;
}

export async function getRun(id: string) {
  const [row] = await getDb().select().from(runs).where(eq(runs.id, id)).limit(1);
  return row ?? null;
}

export async function findingsForRun(runId: string) {
  return getDb().select().from(findings).where(eq(findings.runId, runId)).orderBy(desc(findings.createdAt));
}
