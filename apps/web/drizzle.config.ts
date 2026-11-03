import { defineConfig } from "drizzle-kit";

// drizzle-kit reads no .env files itself; load the local one if present (Node >= 20.12).
try {
  process.loadEnvFile(".env.local");
} catch {
  // no .env.local — fine; `generate` needs no DB and `migrate` uses DATABASE_URL from the environment
}

export default defineConfig({
  dialect: "postgresql",
  schema: "./lib/db/schema.ts",
  out: "./drizzle",
  dbCredentials: {
    url: process.env.DATABASE_URL ?? "postgres://trove:trove@127.0.0.1:54329/trove",
  },
  strict: true,
  verbose: true,
});
