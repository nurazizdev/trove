import crypto from "node:crypto";

// Verify a Trove certificate in Node, matching the engine's Ed25519 signing (canonical JSON =
// sorted keys, compact separators, UTF-8; signature over those exact bytes).

export interface CertJwk {
  kty: string;
  crv: string;
  x: string;
  kid?: string;
}
export interface Certificate {
  payload: Record<string, unknown>;
  signature: string; // base64url
  public_key?: CertJwk;
}

function canonicalize(value: unknown): string {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(canonicalize).join(",") + "]";
  const obj = value as Record<string, unknown>;
  const keys = Object.keys(obj).sort();
  return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalize(obj[k])).join(",") + "}";
}

function b64urlToBuffer(s: string): Buffer {
  return Buffer.from(s.replace(/-/g, "+").replace(/_/g, "/"), "base64");
}

function publicKeyFromJwk(jwk: CertJwk): crypto.KeyObject {
  return crypto.createPublicKey({ key: { kty: jwk.kty, crv: jwk.crv, x: jwk.x }, format: "jwk" });
}

export interface VerifyResult {
  valid: boolean;
  reason: string;
  expired: boolean;
}

/** Verify a certificate. If `trustedJwk` is given, the signature must verify against it (and must
 *  match the key embedded in the cert); otherwise the cert's self-describing key is used. */
export function verifyCertificate(cert: Certificate, trustedJwk?: CertJwk): VerifyResult {
  let jwk = cert.public_key;
  if (trustedJwk) {
    if (jwk && jwk.x !== trustedJwk.x) {
      return { valid: false, reason: "certificate key does not match the published key", expired: false };
    }
    jwk = trustedJwk;
  }
  if (!jwk) return { valid: false, reason: "no public key to verify against", expired: false };

  let ok = false;
  try {
    const key = publicKeyFromJwk(jwk);
    const data = Buffer.from(canonicalize(cert.payload), "utf8");
    ok = crypto.verify(null, data, key, b64urlToBuffer(cert.signature));
  } catch {
    return { valid: false, reason: "malformed certificate or key", expired: false };
  }
  if (!ok) return { valid: false, reason: "signature does not verify", expired: false };

  const expiresAt = cert.payload["expires_at"];
  let expired = false;
  if (typeof expiresAt === "string") {
    const exp = Date.parse(expiresAt);
    // Compare without Date.now() surprises: Date.parse + Date.now is fine at request time.
    if (!Number.isNaN(exp) && Date.now() > exp) expired = true;
  }
  if (expired) return { valid: false, reason: "certificate has expired", expired: true };
  return { valid: true, reason: "valid", expired: false };
}
