import { readFile } from "node:fs/promises";
import path from "node:path";
import { dataDir } from "./paths";
import type { Certificate, CertJwk } from "./verify-cert";
import demoCert from "@/lib/demo/certificate.json";
import demoKeys from "@/lib/demo/trove-keys.json";

// Certificate store. Resolution order: the hosted-platform database (worker-signed certs), then the
// local file store under .data/certificates/<id>.json (written by `trove certify`), then the bundled
// demo certificate — so the verify flow works on a fresh checkout and against live runs alike.

const idRe = /^cert_[A-Za-z0-9_]+$/;

async function fromDatabase(id: string): Promise<Certificate | null> {
  // Fully lazy: no import of the pg client at module load, so pages that never hit the DB stay
  // static. Returns null when there is no database or no matching row.
  if (!process.env.DATABASE_URL) return null;
  try {
    const [{ getDb }, { certificates }, { eq }] = await Promise.all([
      import("@/lib/db/client"),
      import("@/lib/db/schema"),
      import("drizzle-orm"),
    ]);
    const rows = await getDb()
      .select()
      .from(certificates)
      .where(eq(certificates.publicId, id))
      .limit(1);
    const row = rows[0];
    if (!row) return null;
    return {
      payload: row.payload as Record<string, unknown>,
      signature: row.signature,
      public_key: row.publicJwk as unknown as CertJwk,
    };
  } catch {
    return null;
  }
}

export async function loadCertificate(id: string): Promise<Certificate | null> {
  if (!idRe.test(id)) return null;
  const fromDb = await fromDatabase(id);
  if (fromDb) return fromDb;
  try {
    const raw = await readFile(path.join(dataDir(), "certificates", `${id}.json`), "utf8");
    return JSON.parse(raw) as Certificate;
  } catch {
    const demo = demoCert as Certificate;
    return demo.payload.public_id === id ? demo : null;
  }
}

export async function publishedKeys(): Promise<{ keys: CertJwk[] }> {
  try {
    const raw = await readFile(path.join(dataDir(), "trove-keys.json"), "utf8");
    return JSON.parse(raw) as { keys: CertJwk[] };
  } catch {
    return demoKeys as { keys: CertJwk[] };
  }
}
