import { readFile } from "node:fs/promises";
import path from "node:path";
import { dataDir } from "./paths";
import type { Certificate, CertJwk } from "./verify-cert";
import demoCert from "@/lib/demo/certificate.json";
import demoKeys from "@/lib/demo/trove-keys.json";

// Certificate store. The hosted platform keeps these in the database; locally they live under
// .data/certificates/<id>.json (written by `trove certify`). The bundled demo certificate is the
// fallback so the verify flow works on a fresh checkout.

const idRe = /^cert_[A-Za-z0-9_]+$/;

export async function loadCertificate(id: string): Promise<Certificate | null> {
  if (!idRe.test(id)) return null;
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
