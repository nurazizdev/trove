import { randomBytes } from "node:crypto";

// Prefixed, URL-safe row ids for JS-created rows (organizations, projects). Worker-inserted rows
// (runs, findings, certificates) use DB-generated uuids instead, so the worker needs no id logic.
const PREFIX: Record<string, string> = { organization: "org", project: "prj" };

export function newId(model: string): string {
  return `${PREFIX[model] ?? model.slice(0, 3)}_${randomBytes(12).toString("base64url")}`;
}
