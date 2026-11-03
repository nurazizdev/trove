// Lazy Drizzle client. Created on first use, never at import time, and never imported from a
// marketing page — so `next build` keeps those pages static (the hero/report/verify flows depend on
// that). A single pool is reused across dev HMR reloads via a global.

import { drizzle, type NodePgDatabase } from "drizzle-orm/node-postgres";
import { Pool } from "pg";

import * as schema from "./schema";

type DbClient = NodePgDatabase<typeof schema>;

const g = globalThis as unknown as { trovePool?: Pool; troveDb?: DbClient };

export function databaseConfigured(): boolean {
  return Boolean(process.env.DATABASE_URL);
}

export function getPool(): Pool {
  if (!g.trovePool) {
    const connectionString = process.env.DATABASE_URL;
    if (!connectionString) throw new Error("DATABASE_URL is not set");
    g.trovePool = new Pool({ connectionString, max: 10 });
  }
  return g.trovePool;
}

export function getDb(): DbClient {
  if (!g.troveDb) g.troveDb = drizzle({ client: getPool(), schema });
  return g.troveDb;
}

export type DB = DbClient;
