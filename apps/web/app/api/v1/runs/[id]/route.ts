import { NextResponse } from "next/server";

import { getRun } from "@/lib/server/runs";

// Run status (for `trove submit` to poll). Dev-only until auth ships.
const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  if (process.env.NODE_ENV === "production") {
    return new NextResponse(null, { status: 404 });
  }
  const { id } = await params;
  if (!uuidRe.test(id)) {
    return NextResponse.json({ error: "invalid run id" }, { status: 400 });
  }
  const run = await getRun(id);
  if (!run) {
    return NextResponse.json({ error: "run not found" }, { status: 404 });
  }
  return NextResponse.json({
    id: run.id,
    status: run.status,
    verdict: run.verdict,
    killRate: run.killRate,
    publicCertId: run.publicCertId,
    error: run.error,
  });
}
