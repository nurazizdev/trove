import { NextResponse } from "next/server";
import keys from "@/lib/demo/trove-keys.json";

// The public key(s) anyone can use to verify a Trove certificate. JWK Set (OKP / Ed25519).
export const dynamic = "force-static";

export function GET() {
  return NextResponse.json(keys, {
    headers: { "cache-control": "public, max-age=3600", "content-type": "application/jwk-set+json" },
  });
}
