import { existsSync } from "node:fs";

import { NextResponse } from "next/server";

import { createBundledRun, resolveBundledTaskPath } from "@/lib/server/runs";

// Create a run. Dev-only until auth ships: in production this route 404s, so a deploy never exposes
// an unauthenticated run API. It accepts only bundled first-party tasks (resolved under examples/);
// arbitrary uploads are a later slice and, being untrusted, require Docker to run.
const PRESETS = new Set(["quick", "standard", "deep"]);

export async function POST(req: Request) {
  if (process.env.NODE_ENV === "production") {
    return new NextResponse(null, { status: 404 });
  }
  // CSRF guard for the pre-auth dev window: a drive-by page's fetch carries Sec-Fetch-Site:
  // cross-site/same-site. Non-browser clients (the CLI) send no such header and are allowed.
  const site = req.headers.get("sec-fetch-site");
  if (site && site !== "same-origin" && site !== "none") {
    return NextResponse.json({ error: "cross-site requests are not allowed" }, { status: 403 });
  }
  let body: { taskPath?: string; preset?: string };
  try {
    body = (await req.json()) as { taskPath?: string; preset?: string };
  } catch {
    return NextResponse.json({ error: "invalid JSON body" }, { status: 400 });
  }
  const taskPath = (body.taskPath ?? "").trim();
  const preset = PRESETS.has(body.preset ?? "") ? (body.preset as string) : "standard";
  const resolved = taskPath ? resolveBundledTaskPath(taskPath) : null;
  if (!resolved) {
    return NextResponse.json(
      { error: "taskPath must be a bundled task under examples/ (arbitrary uploads need Docker)" },
      { status: 400 },
    );
  }
  if (!existsSync(resolved)) {
    return NextResponse.json({ error: `task not found: ${taskPath}` }, { status: 404 });
  }
  const id = await createBundledRun(resolved, preset);
  const base = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";
  return NextResponse.json({ id, status: "queued", url: `${base}/runs/${id}` }, { status: 201 });
}
