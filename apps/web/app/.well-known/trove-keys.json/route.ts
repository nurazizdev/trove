import { NextResponse } from "next/server";
import { publishedKeys } from "@/lib/server/certs";

// The public key(s) anyone can use to verify a Trove certificate. JWK Set (OKP / Ed25519).
export const runtime = "nodejs";

export async function GET() {
  const keys = await publishedKeys();
  return NextResponse.json(keys, {
    headers: { "cache-control": "public, max-age=300", "content-type": "application/jwk-set+json" },
  });
}
