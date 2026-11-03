# better-auth 1.7.15 + Drizzle 0.45.4 on Next.js 16.4: cheat-sheet

Checked on 2026-11-02 against the official docs and the published package source (npm/jsdelivr) for the exact pinned versions.
Paths are relative to `apps/web`; drop `src/` if the app does not use it. Local DB: `postgres://trove:trove@127.0.0.1:54329/trove` (`scripts/db.mjs`).

## 0. Read first: which source to trust

- **better-auth**: `https://better-auth.com/docs/llms.txt` serves the 1.7.x docs (1.8 is beta). Add `.md` to any page URL for clean Markdown.
- **Drizzle**: `orm.drizzle.team` now documents **v1 RC**, so its relations, casing and migrator pages do not match 0.45.4. v1-only (don't use): `defineRelations`, `snakeCase.table`, `getColumns`, `migrate(db)` without a folder, v3 migration folders, all-schemas `schemaFilter`. 0.45 / kit 0.31 instead: `relations()`, `drizzle({ casing })`, `getTableColumns`, `meta/_journal.json`, `schemaFilter` = `public`. Diff: https://orm.drizzle.team/docs/v0-v1-changes. The 0.45 API below was checked against `https://cdn.jsdelivr.net/npm/drizzle-orm@0.45.4/` and `.../drizzle-kit@0.31.11/index.d.ts`.
- **Next 16**: bundled docs in `node_modules/next/dist/docs/` (proxy: `01-app/03-api-reference/03-file-conventions/proxy.md`).

## 1. Install (pnpm, apps/web)

```bash
pnpm add better-auth@1.7.15 drizzle-orm@0.45.4 pg@8.23.1 zod@^4.6
pnpm add -D drizzle-kit@0.31.11 @types/pg auth@1.7.15   # pg 8.23.1 ships NO types; `auth` = the better-auth CLI
# optional: pnpm add @better-auth/api-key@1.7.15
```
- **CLI**: it is now the **`auth`** package (bins `auth`/`better-auth`, Node >= 22.12). `@better-auth/cli` is frozen at 1.4.21. Pin it (`pnpm exec auth …` or `pnpm dlx auth@1.7.15 …`), because `auth@latest` will drift to 1.8.
- **Versions**: keep `better-auth` and all `@better-auth/*` on **one exact version**, as the 1.7 upgrade guide requires.
- **Adapter package**: the docs install `@better-auth/drizzle-adapter`. `better-auth@1.7.15` depends on it and re-exports it as `better-auth/adapters/drizzle`, so under pnpm strict use either the re-export or a direct dependency at 1.7.15.
- `pg` is already in Next's default `serverExternalPackages`.

Src: https://better-auth.com/docs/installation · https://better-auth.com/docs/adapters/drizzle · https://better-auth.com/docs/concepts/cli · https://registry.npmjs.org/better-auth/1.7.15

## 2. Env vars

```dotenv
# apps/web/.env.local   (Next loads it; the auth CLI loads .env + .env.local from ITS cwd; drizzle-kit loads nothing)
DATABASE_URL=postgres://trove:trove@127.0.0.1:54329/trove
BETTER_AUTH_SECRET=            # >= 32 chars, high entropy
BETTER_AUTH_URL=http://localhost:3000
GITHUB_CLIENT_ID=              # optional; GitHub is enabled only when both are set (section 12)
GITHUB_CLIENT_SECRET=
```
- **Secret**: generate with `pnpm dlx auth@1.7.15 secret` or `node -e "console.log(require('node:crypto').randomBytes(32).toString('base64'))"` (Windows lacks `openssl`).
  - Resolution (source): `secret` → `BETTER_AUTH_SECRET` → `AUTH_SECRET` → default `"better-auth-secret-12345678901234567890"`. The default **throws only when `NODE_ENV=production`**; otherwise it warns (<32 chars / low entropy), and checks are skipped when `NODE_ENV=test` or `TEST` is set. Rotation: `BETTER_AUTH_SECRETS=2:new,1:old` (first encrypts, the rest decrypt).
- **Base URL**: `BETTER_AUTH_URL` sets `baseURL`. If unset, better-auth warns and infers it per request, which the docs advise against. `basePath` defaults to `/api/auth`.
- **Loading env in scripts/tools**: `node --env-file-if-exists=.env.local x.mjs`, `process.loadEnvFile(".env.local")` in a try/catch, or `loadEnvConfig()` from `@next/env` (Next docs).

Src: https://better-auth.com/docs/reference/options (secret, secrets, baseURL) · `better-auth@1.7.15/dist/context/create-context.mjs` · Next `01-app/02-guides/environment-variables.md`

## 3. Drizzle client (node-postgres)

```ts
// src/db/client.ts
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import * as schema from "./schema";

const g = globalThis as unknown as { trovePool?: Pool };
export const pool = g.trovePool ?? new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });
if (process.env.NODE_ENV !== "production") g.trovePool = pool;   // pattern: no new pool per dev HMR reload

export const db = drizzle({ client: pool, schema });  // `schema` (tables + relations) enables db.query.* and better-auth joins
export type DB = typeof db;
```
- **Other forms**: `drizzle(process.env.DATABASE_URL!)` and `drizzle({ connection: { connectionString, ssl } })`. The pool is `db.$client`.
- **Casing (0.45)**: `drizzle({ …, casing: "snake_case" })` maps unnamed columns, and `drizzle.config.ts` then needs the same `casing`. Simpler: **name every column** (`text("org_id")`), as the better-auth CLI already does.
- **Imports**: keep them relative inside `src/db/**` and `src/lib/auth.ts`. Next, the auth CLI (jiti), drizzle-kit (tsx) and Vitest all load these files.

Src: https://orm.drizzle.team/docs/get-started/postgresql-new · `drizzle-orm@0.45.4/node-postgres/driver.d.ts`, `utils.d.ts` (`DrizzleConfig { logger, schema, casing, cache }`)

## 4. Drizzle schema (0.45 API)

```ts
// src/db/schema/app.ts
import { relations } from "drizzle-orm";
import { index, jsonb, pgEnum, pgTable, text, timestamp, uniqueIndex, uuid } from "drizzle-orm/pg-core";
import { organization, user } from "./auth-schema";        // generated by the better-auth CLI (section 15)
import { newId } from "../../lib/id";

const tstz = (name: string) => timestamp(name, { withTimezone: true, mode: "date" }); // timestamptz <-> JS Date

export const runStatus = pgEnum("run_status", ["queued", "running", "succeeded", "failed", "canceled"]);

export const projects = pgTable("projects", {
  id: text("id").primaryKey().$defaultFn(() => newId("project")),     // our own text id (runtime default only)
  orgId: text("org_id").notNull().references(() => organization.id, { onDelete: "cascade" }),
  name: text("name").notNull(),
  slug: text("slug").notNull(),
  createdAt: tstz("created_at").notNull().defaultNow(),
}, (t) => [uniqueIndex("projects_org_slug_uidx").on(t.orgId, t.slug)]);   // 0.45: extra-config returns an ARRAY

export const runs = pgTable("runs", {
  id: uuid("id").primaryKey().defaultRandom(),              // gen_random_uuid(); on PG18 also .default(sql`uuidv7()`)
  projectId: text("project_id").notNull().references(() => projects.id, { onDelete: "cascade" }),
  status: runStatus("status").notNull().default("queued"),
  config: jsonb("config").$type<Record<string, unknown>>().notNull().default({}), // $type = compile-time only
  createdBy: text("created_by").references(() => user.id, { onDelete: "set null" }),
  createdAt: tstz("created_at").notNull().defaultNow(),
  updatedAt: tstz("updated_at").notNull().defaultNow().$onUpdate(() => new Date()),
  startedAt: tstz("started_at"),
}, (t) => [index("runs_status_created_idx").on(t.status, t.createdAt)]);

// Relations = RQB v1 (`relations` from "drizzle-orm"). They drive db.query.* and better-auth joins only (not FKs).
export const projectsRelations = relations(projects, ({ one, many }) => ({
  org: one(organization, { fields: [projects.orgId], references: [organization.id] }),
  runs: many(runs),
}));
export const runsRelations = relations(runs, ({ one }) => ({
  project: one(projects, { fields: [runs.projectId], references: [projects.id] }),
}));
export type Run = typeof runs.$inferSelect; export type NewRun = typeof runs.$inferInsert;
```
```ts
// src/db/schema/index.ts
export * from "./auth-schema";
export * from "./app";
```
- **Defaults**: `$defaultFn`/`$onUpdate` run in JS only, so drizzle-kit and the Python worker don't see them. For worker-inserted rows use `.default(sql\`…\`)` or `defaultNow()`.
- **More builders**: `unique().on(a, b)`, `.unique("n", { nulls: "not distinct" })`, `primaryKey({ columns })`; self-references via `foreignKey({ columns, foreignColumns, name })` or `(): AnyPgColumn => t.id`; `index().using("gin", t.config)`; `integer().generatedAlwaysAsIdentity()`.
- **Timestamps**: plain `timestamp()` is `without time zone` and Drizzle treats it as UTC. `withTimezone: true` stores UTC in Postgres.
- **RQB v1** needs `schema` passed to `drizzle()`: `db.query.projects.findMany({ where: (p, { eq }) => eq(p.orgId, orgId), with: { runs: true } })`.

Src: https://orm.drizzle.team/docs/column-types/pg (jsonb, uuid, timestamp, enum, $defaultFn/$onUpdate) · https://orm.drizzle.team/docs/indexes-constraints · https://orm.drizzle.team/docs/relations-v1-v2 ("Before: drizzle-orm@0.x" blocks = the 0.45 API) · `drizzle-orm@0.45.4/relations.d.ts`

## 5. drizzle.config.ts + drizzle-kit 0.31 commands

```ts
// apps/web/drizzle.config.ts
import { defineConfig } from "drizzle-kit";

try { process.loadEnvFile(".env.local"); } catch {}   // drizzle-kit reads no .env files; dotenv is not installed
export default defineConfig({
  dialect: "postgresql",
  schema: "./src/db/schema/index.ts",                  // file, folder, or glob (forward slashes, also on Windows)
  out: "./drizzle",                                    // SQL files + meta/_journal.json + snapshots
  dbCredentials: { url: process.env.DATABASE_URL! },
  strict: true, verbose: true,                         // push: confirm + print statements
  // migrations: { table: "__drizzle_migrations", schema: "drizzle" },  // defaults; keep in sync with migrate()
  // schemaFilter: ["public"],                         // 0.x default: push/pull only touch `public`
});
```
```bash
pnpm drizzle-kit generate --name auth_init          # schema vs last snapshot -> drizzle/0000_auth_init.sql (no DB needed)
pnpm drizzle-kit generate --custom --name backfill  # empty migration for hand-written SQL
pnpm drizzle-kit migrate                            # apply pending files; history in drizzle.__drizzle_migrations
pnpm drizzle-kit push                               # dev-only schema->DB sync, no files (never mix with migrate on a shared DB)
pnpm drizzle-kit check | up | pull | studio | drop  # `drop` (remove a generated migration) exists in 0.x only
```
- **Statement separator**: `--> statement-breakpoint` splits statements inside a migration.
- **Branch conflicts**: `meta/_journal.json` conflicts when two branches both generate. Delete your branch's migration, rebase, then regenerate.

Src: https://orm.drizzle.team/docs/drizzle-config-file · https://orm.drizzle.team/docs/kit-overview · `drizzle-kit@0.31.11/index.d.ts` (Config type) and `bin.cjs` (generate: `name`, `custom`, `prefix`; push: `strict`, `verbose`, `force`)

## 6. Running migrations programmatically

```js
// apps/web/scripts/migrate.mjs   ->  node --env-file-if-exists=.env.local scripts/migrate.mjs
import { fileURLToPath } from "node:url";
import { drizzle } from "drizzle-orm/node-postgres";
import { migrate } from "drizzle-orm/node-postgres/migrator";
import pg from "pg";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 2 });
const lock = await pool.connect();                       // optional: serialize concurrent migrators (web + CI)
try {
  await lock.query("select pg_advisory_lock(727274)");
  await migrate(drizzle({ client: pool }), {
    migrationsFolder: fileURLToPath(new URL("../drizzle", import.meta.url)), // REQUIRED in 0.45
    // migrationsTable / migrationsSchema: must match drizzle.config `migrations` if customized
  });
} finally {
  await lock.query("select pg_advisory_unlock(727274)").catch(() => {});
  lock.release();
  await pool.end();                                      // otherwise the process does not exit
}
```
- **0.45 migrator (source)**: it reads `<folder>/meta/_journal.json` (else "Can't find meta/_journal.json file"), creates `drizzle.__drizzle_migrations(id serial, hash text, created_at bigint)`, and runs all pending files in **one transaction**.
- **Ordering trap**: it applies only entries whose journal `when` is **newer than the last applied `created_at`**, so an older-timestamped migration that lands later (after a branch merge) is **silently skipped**. The v1 docs' `migrate(db)` and "applies every missing migration" do not describe 0.45.

Src: https://orm.drizzle.team/docs/migrations · `drizzle-orm@0.45.4/node-postgres/migrator.d.ts`, `migrator.js`, `pg-core/dialect.js`

## 7. Transactions, raw SQL, `FOR UPDATE SKIP LOCKED`

```ts
import { asc, eq, sql } from "drizzle-orm";
import { db } from "../db/client";
import { runs } from "../db/schema";

// Claim one queued run; the row lock is held until the transaction ends.
export function claimRun() {
  return db.transaction(async (tx) => {
    const [next] = await tx.select({ id: runs.id }).from(runs)
      .where(eq(runs.status, "queued"))
      .orderBy(asc(runs.createdAt))
      .limit(1)
      .for("update", { skipLocked: true });   // strength: update | no key update | share | key share; cfg: { of?, noWait? | skipLocked? }
    if (!next) return null;
    const [claimed] = await tx.update(runs)
      .set({ status: "running", startedAt: new Date() })
      .where(eq(runs.id, next.id))
      .returning();
    return claimed ?? null;
  }, { isolationLevel: "read committed" });   // also accessMode, deferrable
}

// Same claim as one statement. On node-postgres db.execute returns a pg QueryResult -> read `.rows`.
const res = await db.execute<{ id: string }>(sql`
  update ${runs} set status = 'running', started_at = now()
  where id = (select id from ${runs} where status = 'queued'
              order by created_at limit 1 for update skip locked)
  returning id`);
const claimedId = res.rows[0]?.id ?? null;
```
- **Transactions**: with a `Pool`, `db.transaction` checks out one dedicated client. Use **`tx`** inside the callback (`db` there runs outside the transaction and can starve a small pool). `tx.rollback()` throws to roll back; any thrown error rolls back and is rethrown; nested `tx.transaction()` is a SAVEPOINT.
- **`sql` template**: values become bound params (`$1`). `${table}` renders as `"runs"`, but `${table.col}` renders as `"runs"."col"`, which is **invalid as an `UPDATE … SET` target**: write SET columns literally or use `sql.identifier("col")`.
  - Helpers: `sql.raw(str)` (unescaped), `sql.join(chunks, sql\`, \`)`, `` sql<number>`count(*)`.mapWith(Number) ``, `sql.placeholder("x")` + `.prepare("name")`.
- **Python worker**: the same claim works over psycopg; compare the enum to text literals (`'queued'`).

Src: https://orm.drizzle.team/docs/transactions · https://orm.drizzle.team/docs/sql · `drizzle-orm@0.45.4/pg-core/query-builders/select.d.ts` (`for(strength, config)`), `select.types.d.ts` (`LockConfig`), `pg-core/db.d.ts` (`execute`, `transaction`), `node-postgres/session.js`, `sql/sql.js`

## 8. better-auth server instance

```ts
// src/lib/auth.ts  — NO `import "server-only"` here: the auth CLI can't load it ("remove import 'server-only' … temporarily")
import { betterAuth } from "better-auth";
import { drizzleAdapter } from "better-auth/adapters/drizzle"; // == @better-auth/drizzle-adapter (docs' import)
import { nextCookies } from "better-auth/next-js";
import { organization } from "better-auth/plugins";            // or "better-auth/plugins/organization"
import { db } from "../db/client";
import * as schema from "../db/schema";
import { newId } from "./id";
import { sendMail } from "./mail";                             // must not be awaited in callbacks (timing attacks)
import { ac, admin, member, owner } from "./permissions";       // section 14; the SAME roles go to organizationClient

const github = process.env.GITHUB_CLIENT_ID && process.env.GITHUB_CLIENT_SECRET
  ? { clientId: process.env.GITHUB_CLIENT_ID, clientSecret: process.env.GITHUB_CLIENT_SECRET }
  : null;

export const auth = betterAuth({
  appName: "Trove",                      // baseURL <- BETTER_AUTH_URL, secret <- BETTER_AUTH_SECRET
  database: drizzleAdapter(db, {
    provider: "pg",                      // "pg" | "mysql" | "sqlite"; pg also enables native uuid/json/arrays
    schema: {                            // KEYS = better-auth model names (or your modelName); VALUES = Drizzle tables
      user: schema.user, session: schema.session, account: schema.account, verification: schema.verification,
      organization: schema.organization, member: schema.member, invitation: schema.invitation,
    },                                   // omit `schema` -> falls back to db._.fullSchema (drizzle({ schema }))
    transaction: true,                   // DEFAULT false: multi-write flows (reset + revoke sessions) are not atomic
    // usePlural: false, camelCase: false (generated column naming), debugLogs: false, schemaName: "auth" (pgSchema)
  }),
  emailAndPassword: {
    enabled: true,
    minPasswordLength: 12,
    requireEmailVerification: true,
    revokeSessionsOnPasswordReset: true,
    sendResetPassword: async ({ user, url }) => { void sendMail({ to: user.email, subject: "Reset your password", text: url }); },
  },
  emailVerification: {
    sendOnSignUp: true,
    autoSignInAfterVerification: true,
    sendVerificationEmail: async ({ user, url }) => { void sendMail({ to: user.email, subject: "Verify your email", text: url }); },
  },
  socialProviders: github ? { github } : {},
  session: { cookieCache: { enabled: true, maxAge: 5 * 60 } },       // section 19
  rateLimit: { enabled: true },          // default: on only when NODE_ENV=production; memory storage
  trustedOrigins: process.env.NODE_ENV === "production" ? [] : ["http://127.0.0.1:3000"], // baseURL origin is implicit
  advanced: { database: { generateId: ({ model }) => newId(model) } }, // section 16
  plugins: [
    organization({
      ac, roles: { owner, admin, member },
      requireEmailVerificationOnInvitation: true,
      sendInvitationEmail: async (data) => {
        void sendMail({ to: data.email, subject: `Join ${data.organization.name}`,
          text: `${process.env.BETTER_AUTH_URL}/accept-invitation/${data.id}` });
      },
    }),
    nextCookies(),                       // MUST be the last plugin
  ],
});
export type Session = typeof auth.$Infer.Session;   // { session, user } incl. plugin fields (activeOrganizationId)
```
- **Adapter resolution**: the adapter does `schema[modelName]` and resolves fields by **Drizzle property key**, not SQL column name. Errors: `The model "x" was not found in the schema object`, `The field "y" does not exist in the "x" Drizzle schema`. Plugin tables must be in the object too (`rateLimit` with `storage: "database"`, `apikey`).
- **Schema validation** runs **at init in every environment, production included** (the options page says "outside production"; the source enables it everywhere). A mismatch fails **every auth request**, while un-applied migrations go undetected. Manual check: `pnpm exec auth check schema`; opt out with `advanced.database.validateSchema: false`.
- **Joins** are off by default. 1.7 enables them with `advanced: { database: { joins: true } }` (`experimental.joins` is gone), and they need the generated `relations()` in the schema object.

Src: https://better-auth.com/docs/adapters/drizzle · https://better-auth.com/docs/concepts/database (schema validation, ID generation) · https://better-auth.com/docs/guides/1-7-upgrade-guide · `@better-auth/drizzle-adapter@1.7.15/dist/index.d.mts`, `dist/index.mjs`

## 9. Route handler (App Router)

```ts
// src/app/api/auth/[...all]/route.ts     (exact path; keep basePath /api/auth)
import { toNextJsHandler } from "better-auth/next-js";
import { auth } from "../../../../lib/auth";

export const { GET, POST } = toNextJsHandler(auth);   // the helper also returns PATCH, PUT, DELETE (same handler)
```
- **Windows**: PowerShell treats `[ ]` as wildcards, so pass `-LiteralPath` to Get-Content, Set-Content and Remove-Item for these paths.
- **GitHub OAuth callback**: `http://localhost:3000/api/auth/callback/github`.

Src: https://better-auth.com/docs/integrations/next · `better-auth@1.7.15/dist/integrations/next-js.mjs`

## 10. Session on the server (RSC, Server Action, Route Handler)

```ts
// src/lib/session.ts  — data access layer
import { cache } from "react";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { auth } from "./auth";

export const getSession = cache(async () => auth.api.getSession({ headers: await headers() })); // { session, user } | null
export async function requireSession() {
  const s = await getSession();
  if (!s) redirect("/login");
  return s;
}
```
```tsx
export default async function Page() {                       // Server Component
  const { user, session } = await requireSession();
  return <h1>{user.name} · org {session.activeOrganizationId ?? "none"}</h1>;
}
export async function GET(req: Request) {                    // Route Handler: use the request's headers
  const s = await auth.api.getSession({ headers: req.headers });
  return s ? Response.json({ user: s.user }) : Response.json({ error: "unauthorized" }, { status: 401 });
}
// Server Action: "use server"; const s = await auth.api.getSession({ headers: await headers() }); check, then act.
```
- **Query options**: `query: { disableCookieCache: true }` forces a DB read for sensitive operations. `query: { disableRefresh: true }` skips the session refresh.
- **Cookies**: **RSCs cannot set cookies**, so refreshes and cookie-cache updates there are not persisted (`nextCookies` skips the refresh for `RSC: 1`). Put sign-in/up and `setActiveOrganization` in Server Actions or Route Handlers. Without `nextCookies()`, `auth.api.signInEmail`/`signUpEmail` in a Server Action **sets no cookie**.

Src: https://better-auth.com/docs/integrations/next (RSC and Server actions) · https://better-auth.com/docs/concepts/api · `dist/api/routes/session.mjs`

## 11. Protecting routes in Next 16 (`proxy.ts`)

```ts
// src/proxy.ts  (project root or src/, same level as app/; `middleware.ts` is deprecated)
import { NextResponse, type NextRequest } from "next/server";
import { getSessionCookie } from "better-auth/cookies";

export function proxy(request: NextRequest) {
  // Optimistic: checks only that a session cookie EXISTS (handles the __Secure- prefix). Not validation.
  if (!getSessionCookie(request)) {      // custom prefix: getSessionCookie(request, { cookiePrefix: "trove" })
    const url = new URL("/login", request.url);
    url.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}
export const config = { matcher: ["/app/:path*"] };   // constants only; never match /api/auth/*
```
Full DB-backed check instead (Next 16's proxy runs on Node, so `auth.api` works). It costs one DB hit per matched request, prefetches included:
```ts
import { auth } from "./lib/auth";
export async function proxy(request: NextRequest) {
  const session = await auth.api.getSession({ headers: request.headers });  // docs use `await headers()`
  return session ? NextResponse.next() : NextResponse.redirect(new URL("/login", request.url));
}
```
- **`runtime` export**: don't add one. Next 16 proxy is Node-only and **throws** if `runtime` is set.
- **Server Functions** are POSTs to the page route, and a matcher can skip them. **Re-check auth in every Server Action and Route Handler** (`requireSession()`); the proxy is only an optimistic gate.
- **Cookie cache in the proxy**: `getCookieCache(request)` (from `better-auth/cookies`) decodes `session_data`. It needs `cookieCache` and `BETTER_AUTH_SECRET`, plus `{ strategy }` if the strategy isn't `compact`.
- **Broad matchers** must exclude `api/auth`, `_next/static`, `_next/image`, `favicon.ico` and the public routes.

Src: https://better-auth.com/docs/integrations/next (Auth Protection, Next.js 16+ Proxy) · Next `03-file-conventions/proxy.md` (lines 23, 58, 75, 249-255) · `better-auth@1.7.15/dist/cookies/index.mjs`

## 12. GitHub only when env vars exist

- **Server**: `socialProviders: github ? { github } : {}` (section 8). Equivalent: `github: { enabled: Boolean(id && secret), clientId: id ?? "", clientSecret: secret ?? "" }`. Every provider accepts `enabled?: boolean` or an (async) function returning its config; `enabled: false` skips it with no "missing clientId" warning.
- **UI**: compute `Boolean(process.env.GITHUB_CLIENT_ID && process.env.GITHUB_CLIENT_SECRET)` in a Server Component and pass it to the button as a prop.
- **Sign-in call**: `authClient.signIn.social({ provider: "github", callbackURL: "/app", errorCallbackURL: "/login?error=1", newUserCallbackURL: "/app/welcome" })`.
- **Email access**: the `user:email` scope is required; GitHub Apps need "Email addresses: Read-only", or you get `email_not_found`. A private primary email also gives `email: null`, so add a `mapProfileToUser` fallback. GitHub issues no refresh tokens.
- **Options**: `disableSignUp`, `disableImplicitSignUp`, `scope`, `redirectURI`, `mapProfileToUser`, `overrideUserInfoOnSignIn`.

Src: https://better-auth.com/docs/authentication/github · https://better-auth.com/docs/concepts/oauth · `@better-auth/core@1.7.15/dist/social-providers/index.d.mts` (`SocialProviders … & { enabled? }`), `better-auth/dist/context/create-context.mjs`

## 13. Email + password

| Option (`emailAndPassword.*`) | Default | Note |
|---|---|---|
| `enabled` | `false` | required |
| `disableSignUp` | `false` | |
| `minPasswordLength` / `maxPasswordLength` | `8` / `128` | 400 `PASSWORD_TOO_SHORT` / `PASSWORD_TOO_LONG` |
| `requireEmailVerification` | `false` | Sign-in returns 403 `EMAIL_NOT_VERIFIED` until verified. **Without `emailVerification.sendVerificationEmail`, sign-in is always 403.** |
| `autoSignIn` | `true` | sign-up creates a session |
| `sendResetPassword({ user, url, token }, request)` | — | if missing, `requestPasswordReset` only logs an error |
| `resetPasswordTokenExpiresIn` | `3600` s | |
| `onPasswordReset({ user }, request)` | — | |
| `revokeSessionsOnPasswordReset` | `false` | atomic only with adapter `transaction: true` |
| `onExistingUserSignUp`, `customSyntheticUser`, `password: { hash, verify }` | scrypt | |

`emailVerification`: `sendVerificationEmail({ user, url, token }, request)`, `sendOnSignUp` (undefined = follow `requireEmailVerification`), `sendOnSignIn` (`false`), `autoSignInAfterVerification`, `expiresIn` (`3600`).

```ts
// client                                                         // server (auth.api, body/query/headers objects)
await authClient.signUp.email({ name, email, password, callbackURL: "/app" });  // auth.api.signUpEmail({ body: { name, email, password } })
await authClient.signIn.email({ email, password, rememberMe: true });          // auth.api.signInEmail({ body: { email, password }, headers })
await authClient.requestPasswordReset({ email, redirectTo: "/reset-password" }); // link -> /reset-password?token=… | ?error=INVALID_TOKEN
await authClient.resetPassword({ newPassword, token });                        // auth.api.resetPassword({ body: { newPassword, token } })
await authClient.sendVerificationEmail({ email, callbackURL: "/app" });         // auth.api.verifyEmail({ query: { token } })
await authClient.signOut({ fetchOptions: { onSuccess: () => router.push("/login") } });
```
- **Sign-up result**: `signUpEmail` returns `{ token, user }`; `token` is `null` when verification is required or `autoSignIn` is false. In those modes a **duplicate email returns the same 200 with a synthetic user** (enumeration protection) instead of 422 `USER_ALREADY_EXISTS…`. Bad credentials: 401 `INVALID_EMAIL_OR_PASSWORD`.
- **Email sending**: don't `await` sends in these callbacks (timing attacks). On serverless use `waitUntil` or `advanced.backgroundTasks.handler`.

Src: https://better-auth.com/docs/authentication/email-password · https://better-auth.com/docs/reference/options (emailAndPassword, emailVerification) · `dist/api/routes/sign-up.mjs`, `sign-in.mjs`, `password.mjs`

## 14. Organization plugin

**Options** (`organization({...})`, defaults): `allowUserToCreateOrganization` `true` (bool or `(user) => bool`), `organizationLimit` unlimited, `creatorRole` `"owner"` (or `"admin"`), `membershipLimit` `100`, `invitationExpiresIn` 48 h, `invitationLimit` `100`, `cancelPendingInvitationsOnReInvite` `false`, `requireEmailVerificationOnInvitation` (section 16).
Also: `sendInvitationEmail(data)`, `schema` (per-table `modelName`/`fields`/`additionalFields`), `teams: { enabled }`, `ac` + `roles`, `dynamicAccessControl`, `organizationHooks`. Client: `organizationClient()` from `better-auth/client/plugins` (section 17).

| Action | Client (`authClient.organization.*`) | Server (`auth.api.*`, pass `headers` unless noted) |
|---|---|---|
| Create | `create({ name, slug, logo?, metadata? })` | `createOrganization({ body: { name, slug }, headers })`. With no headers, pass `body.userId`: a system action that skips `allowUserToCreateOrganization` and sets no active org. Headers without a valid session give 401. |
| Slug free? | `checkSlug({ slug })` | `checkOrganizationSlug({ body: { slug } })` (400 if taken) |
| Set active | `setActive({ organizationId })` (`null` unsets) | `setActiveOrganization({ body: { organizationId }, headers })`. Checks membership (403 otherwise), then rewrites the session row and cookie. |
| My orgs | `useListOrganizations()` / `list()` | `listOrganizations({ headers })` |
| Full org | `useActiveOrganization()` / `getFullOrganization({ query })` | `getFullOrganization({ query: { organizationId }, headers })` → org + members (capped at 100) + invitations |
| List members | `listMembers({ query: { organizationId, limit, offset, sortBy, sortDirection } })` | `listMembers({ query, headers })` → **`{ members, total }`** (caller must be a member, else 403) |
| My member / role | `getActiveMember()`, `getActiveMemberRole()` | `getActiveMember({ headers })`, `getActiveMemberRole({ query: { organizationId? }, headers })` → **`{ role }`** |
| Permission | `hasPermission({ permissions })`; sync `checkRolePermission({ role, permissions })` (static roles only) | `hasPermission({ headers, body: { organizationId, permissions: { member: ["create"] } } })` → `{ success, error }` |
| Invite / accept | `inviteMember({ email, role, organizationId?, resend? })`, `acceptInvitation({ invitationId })` | `createInvitation({ body, headers })`, `acceptInvitation({ body: { invitationId }, headers })` (session email must equal invite email) |
| Add directly | — | `addMember({ body: { userId, role, organizationId } })` (**server-only**, no invite) |
| Change / remove | `updateMemberRole({ memberId, role })`, `removeMember({ memberIdOrEmail })`, `leave({ organizationId })` | same names with `{ body, headers }` |

- **Default roles**: `owner` (everything), `admin` (all except deleting the org or changing the owner), `member` (read only). Default statements: `organization: [update, delete]`, `member: [create, update, delete]`, `invitation: [create, cancel]`, `team: [create, update, delete]`, `ac: [create, read, update, delete]`. Multiple roles are stored as **one comma-separated string** (`"admin,member"`), so split before comparing.
- **Active org**: `session.session.activeOrganizationId` is `null` after sign-in. Creating an org with headers makes it active (unless `keepCurrentActiveOrganization: true`). To set it at login, use a `databaseHooks.session.create.before` hook returning `{ data: { ...session, activeOrganizationId } }`. `hasPermission` without `organizationId` uses the active org, or returns 400 `NO_ACTIVE_ORGANIZATION`.
- **Tenant isolation**: the active org is only a convenience. For `/app/[org]/…`, check the `member` row (userId + orgId) on every data path.

```ts
// src/lib/permissions.ts — custom access control, imported by both auth.ts and auth-client.ts
import { createAccessControl } from "better-auth/plugins/access";            // not "better-auth/plugins" (bundle size)
import { adminAc, defaultStatements, memberAc, ownerAc } from "better-auth/plugins/organization/access";
export const ac = createAccessControl({ ...defaultStatements, project: ["create", "update", "delete"], run: ["create", "cancel"] } as const);
export const owner = ac.newRole({ ...ownerAc.statements, project: ["create", "update", "delete"], run: ["create", "cancel"] });
export const admin = ac.newRole({ ...adminAc.statements, project: ["create", "update"], run: ["create", "cancel"] });
export const member = ac.newRole({ ...memberAc.statements, run: ["create"] });
// server: organization({ ac, roles: { owner, admin, member } })   client: organizationClient({ ac, roles: { owner, admin, member } })
// Redefining owner/admin/member REPLACES their defaults -> spread the *Ac.statements as above.
```
**Brief's names**: `memberships` = `member`; `organizations.plan` = `organization({ schema: { organization: { additionalFields: { plan: { type: "string", input: false, defaultValue: "free" } } } } })`. Renaming via `modelName: "organizations"` also renames the adapter key, so keeping the defaults is simpler.

Src: https://better-auth.com/docs/plugins/organization (Installation, Organization, Active Organization, Invitations, Members, Access Control, Schema, Options) · `better-auth@1.7.15/dist/plugins/organization/{organization,client}.mjs`, `routes/crud-{org,members,invites}.mjs`, `access/statement.mjs`

## 15. Tables / columns and generating the Drizzle schema

The CLI's pg output uses camelCase **property keys** with snake_case **columns** (adapter `camelCase: true` keeps camelCase columns). IDs are `text("id").primaryKey()`, and FKs use **`onDelete: "cascade"`**.

| Table | Columns (property → `column`); NN = not null |
|---|---|
| `user` | `id`; `name` NN; `email` NN unique; `emailVerified`→`email_verified` bool NN default false; `image`; `createdAt`→`created_at` NN defaultNow; `updatedAt`→`updated_at` NN defaultNow + `$onUpdate` |
| `session` | `id`; `expiresAt` NN; `token` NN unique (the cookie value); `createdAt` NN; `updatedAt` NN; `ipAddress`; `userAgent`; `userId`→`user_id` NN FK→user (idx); **org plugin:** `activeOrganizationId`→`active_organization_id` (+ `activeTeamId` with teams) |
| `account` | `id`; `accountId` NN; `providerId` NN (`"credential"` for passwords, `accountId` = user id); `userId` NN FK→user (idx); `accessToken`, `refreshToken`, `idToken`, `accessTokenExpiresAt`, `refreshTokenExpiresAt`, `scope`, `password` (hash); `createdAt` NN; `updatedAt` NN |
| `verification` | `id`; `identifier` NN (idx); `value` NN; `expiresAt` NN; `createdAt` NN; `updatedAt` NN |
| `organization` | `id`; `name` NN; `slug` NN unique; `logo`; `createdAt` NN; `metadata` (**text**, JSON-stringified) |
| `member` | `id`; `organizationId` NN FK→organization (idx); `userId` NN FK→user (idx); `role` NN default `"member"`; `createdAt` NN |
| `invitation` | `id`; `organizationId` NN FK (idx); `email` NN (idx); `role`; `status` NN default `"pending"` (pending/accepted/rejected/canceled); `expiresAt` NN; `createdAt` NN; `inviterId`→`inviter_id` NN FK→user (+ `teamId` with teams) |

- **Optional tables**: `team` + `team_member` (`teams.enabled`); `organization_role` (`dynamicAccessControl`); `rate_limit` (`key` unique, `count`, `last_request` bigint) for `rateLimit.storage: "database"`; `apikey` (API-key plugin).
- **ID column types**: `text`, except `generateId: "uuid"` (`uuid` with a `gen_random_uuid()` default, FKs typed uuid) and `"serial"` (identity integers).

```bash
cd apps/web     # CLI reads .env/.env.local from cwd; auto-finds auth.ts in ./, lib/, utils/, server/, auth/ (also under src/, app/)
pnpm exec auth generate --config src/lib/auth.ts --output src/db/schema/auth-schema.ts --yes   # default output ./auth-schema.ts
pnpm drizzle-kit generate --name auth && pnpm drizzle-kit migrate
pnpm exec auth check schema            # checks the TS schema object (not the live DB)
```
- **Regenerate** after any schema-affecting change (plugins, `additionalFields`, teams, `rateLimit.storage: "database"`, `generateId` mode). `auth migrate` is Kysely-only, so with Drizzle it is always generate, then drizzle-kit.
- **Overwrites**: `generate` replaces the file (it prompts unless `--yes`), so **hand edits are lost**. Generate to a scratch path and diff.
- **Recommended edits**: add `{ withTimezone: true }` to every `timestamp(...)` (the CLI emits plain `timestamp`; the adapter handles both). Optionally add `uniqueIndex().on(t.organizationId, t.userId)` on `member` (none is generated). Extra indexes are fine; missing columns or tables fail validation.
- **First run**: if `auth.ts` imports the output before it exists, CLI 1.7 writes a temporary empty file when that import resolves to `--output`. That only works while the barrel exports nothing that uses those tables: `drizzle({ schema })` evaluates `relations()` at construction, so `app.ts`'s `one(organization, …)` on an empty module throws. Run the first `generate` before adding `app.ts`. To generate without a DB: `--adapter drizzle --dialect postgresql` (the config still loads).
- **Raw SQL / worker**: `user` is a reserved word, so quote it as `"user"` in psycopg and use the snake_case column names.

Src: https://better-auth.com/docs/concepts/database (Core Schema) · https://better-auth.com/docs/concepts/cli · https://better-auth.com/docs/plugins/organization#schema · `@better-auth/core@1.7.15/dist/db/get-tables.mjs` · `auth@1.7.15/dist/api.mjs` (Drizzle generator), `dist/index.mjs` (config discovery, env loading)

## 16. ID generation (yes, our own format works)

`advanced.database.generateId` (checked against the source):

| Value | Behavior |
|---|---|
| (default) | `generateId()` produces a **32-char base62** string. |
| `({ model, size }) => string \| false \| undefined` | Your function, called per insert. `model` is the default model name (`"user"`, `"session"`, `"account"`, `"verification"`, `"organization"`, `"member"`, `"invitation"`, …). Returning `false`/`undefined` lets the DB default fill that model. |
| `"uuid"` | On pg, **better-auth sends no id; the DB default generates it**. The CLI emits `uuid("id").default(sql\`pg_catalog.gen_random_uuid()\`)`; on PG18 you may use `uuidv7()`. |
| `"serial"` | DB identity integers; IDs come back as strings. |
| `false` | No IDs anywhere; the DB must default every table. |

```ts
// src/lib/id.ts
import { randomBytes } from "node:crypto";
const PREFIX: Record<string, string> = { user: "usr", session: "ses", account: "acc", verification: "vrf",
  organization: "org", member: "mem", invitation: "inv", project: "prj" };
export const newId = (model: string) => `${PREFIX[model] ?? model.slice(0, 3)}_${randomBytes(16).toString("base64url")}`;
```
- **Scope**: the function only makes **row IDs**. Session tokens and reset/verification tokens still use better-auth's own random generator. Columns must be `text`.
- **Invitations**: with a custom function, `serial` or `false`, invitation accept/reject/get **require a verified email** unless `requireEmailVerificationOnInvitation: false` is set explicitly. The default and `"uuid"` keep the plain email-link flow. Invitation IDs are the accept-link secret, so keep them unguessable.

Src: https://better-auth.com/docs/concepts/database#id-generation · https://better-auth.com/docs/reference/options (advanced.database) · `@better-auth/core@1.7.15/dist/db/adapter/get-id-field.mjs`, `utils/id.mjs` · `better-auth/dist/db/internal-adapter.mjs`

## 17. Client (`better-auth/react`)

```ts
// src/lib/auth-client.ts
import { createAuthClient } from "better-auth/react";            // React hooks; NOT "better-auth/client" in React code
import { inferAdditionalFields, organizationClient } from "better-auth/client/plugins";
import type { auth } from "./auth";                              // type-only: keeps server code out of the bundle
import { ac, admin, member, owner } from "./permissions";

export const authClient = createAuthClient({
  // baseURL omitted = same origin; with a non-default basePath pass the full URL incl. path
  plugins: [organizationClient({ ac, roles: { owner, admin, member } }), inferAdditionalFields<typeof auth>()],
});
export const { useSession, signIn, signUp, signOut } = authClient;
```
- **Results and errors**: calls return `{ data, error }` (`error.status`, `.code`, `.message`). Global handling: `createAuthClient({ fetchOptions: { onError } })`; rate-limited responses carry `X-Retry-After`.
- **Hooks** (nanostores, client components only): `useSession()` returns `{ data, isPending, error, refetch }`; `authClient.useListOrganizations()`, `useActiveOrganization()`, `useActiveMember()`, `useActiveMemberRole()` refetch after org mutations.
- **Types**: `typeof authClient.$Infer.Session`. Org additional fields: `organizationClient({ schema: inferOrgAdditionalFields<typeof auth>() })`.
- **tsconfig**: inference needs `strict` (or `strictNullChecks`). Don't enable `declaration`/`composite` in the app tsconfig ("exceeding maximum length").

Src: https://better-auth.com/docs/concepts/client · https://better-auth.com/docs/concepts/typescript · https://better-auth.com/docs/plugins/organization#additional-fields-1 · `dist/plugins/organization/client.mjs`

## 18. Calling auth APIs server-side (tests, scripts, seeds)

- **Call shape**: `auth.api.<endpoint>({ body, query, headers, returnHeaders?: true, asResponse?: true })`. Failures throw `APIError`; check with `isAPIError(e)` and read `e.status`/`e.message` (both from `better-auth/api`).
- **Free passes for server calls**: `auth.api` calls are **never rate-limited**. `NODE_ENV=test` disables the origin check and secret validation, and calls without Origin/Fetch-Metadata headers pass anyway.
- **`nextCookies()` outside Next** (Vitest, scripts) is safe: it swallows "`cookies` was called outside a request scope" (checked against Next 16.4.4).

```ts
// test/auth.int.test.ts (Vitest)
import { afterAll, expect, it } from "vitest";
import { eq } from "drizzle-orm";
import { auth } from "../src/lib/auth";
import { db, pool } from "../src/db/client";
import { user } from "../src/db/schema";

const cookieHeader = (h: Headers) => new Headers({ cookie: h.getSetCookie().map((c) => c.split(";")[0]).join("; ") });

async function signedIn(email: string, password = "test-password-123") {
  await auth.api.signUpEmail({ body: { name: "Test", email, password } });  // token null: verification required
  await db.update(user).set({ emailVerified: true }).where(eq(user.email, email));
  const { headers } = await auth.api.signInEmail({ body: { email, password }, returnHeaders: true });
  return cookieHeader(headers);                                             // Set-Cookie -> Cookie
}

it("org flow", async () => {
  const headers = await signedIn(`t${Date.now()}@example.test`);
  expect((await auth.api.getSession({ headers }))?.user.emailVerified).toBe(true);
  const org = await auth.api.createOrganization({ body: { name: "Acme", slug: `acme-${Date.now()}` }, headers });
  const { members, total } = await auth.api.listMembers({ query: { organizationId: org.id }, headers });
  expect([total, members[0]?.role]).toEqual([1, "owner"]);
});
afterAll(() => pool.end());
```
- **Env**: Vitest does not load `.env.local`, so `DATABASE_URL` would be undefined. In a `setupFiles` entry call `loadEnvConfig(process.cwd())` from `@next/env` (the Next docs' test recipe; add `@next/env` as a devDependency under pnpm) or `process.loadEnvFile(".env.local")`.
- **Side effects**: `sendOnSignUp: true` calls `sendVerificationEmail` during tests, so stub `sendMail` or point it at the dev mail log. Scrypt is slow; a test-only config may override `emailAndPassword.password.{hash,verify}`.
- **`testUtils()`** (from `better-auth/plugins`) belongs in a **separate test-only auth instance**, not in production; get helpers via `const t = (await testAuth.$context).test`.
  - `t.saveUser(t.createUser({ email }))`, `t.getAuthHeaders({ userId })`, `t.login({ userId })` → `{ headers, cookies, token, session, user }`, `t.getCookies({ userId, domain })` (Playwright), `t.createOrganization()` / `saveOrganization()` / `addMember({ userId, organizationId, role })`, `testUtils({ captureOTP: true })` + `t.getOTP(email)`. A conditional spread into `plugins` breaks `ctx.test` typing.
- **E2E**: Playwright via `/api/auth/sign-in/email` hits the built-in 3-per-10 s limit whenever rate limiting is on.

Src: https://better-auth.com/docs/concepts/api · https://better-auth.com/docs/plugins/test-utils · https://better-auth.com/docs/concepts/rate-limit · `dist/integrations/next-js.mjs`

## 19. Rate limit, trusted origins, cookies, sessions

- **Rate limit defaults**: `enabled` = `NODE_ENV === "production"`, `window: 10` s, `max: 100`, memory storage (secondary storage if configured); `/sign-in/email` has a built-in 3 per 10 s rule. Per path: `customRules: { "/sign-in/email": { window: 10, max: 3 }, "/get-session": false }`.
  - Several instances: `storage: "database"` adds the `rateLimit` table (regenerate, add it to the adapter schema). A custom store needs `consume(key, rule)`; 1.7 dropped `get`/`set`.
  - **A Server-Action login calling `auth.api.signInEmail` is NOT rate-limited.** Have the browser call `authClient.signIn.email`, or throttle it yourself.
  - The client IP comes from `x-forwarded-for`; behind proxies set `advanced.ipAddress.ipAddressHeaders: ["x-real-ip"]` or `trustedProxies`.
- **Trusted origins**: the `baseURL` origin is always trusted; add others with `trustedOrigins` (array or `(request) => Promise<string[]>`, wildcards like `*.example.com`, `https://*.example.com`).
  - They gate the CSRF Origin check and `callbackURL`/`redirectTo`/`errorCallbackURL`/`newUserCallbackURL`. A mismatch returns 403 `INVALID_ORIGIN` (for example browsing `127.0.0.1` while `BETTER_AUTH_URL` is `localhost`).
  - Never set `advanced.disableOriginCheck` (it also disables CSRF protection); keep localhost origins out of production.
- **Cookies**: `better-auth.session_token` (signed), plus `better-auth.session_data` (cookie cache) and `better-auth.dont_remember`. In production they become `__Secure-…` + `Secure` (force with `advanced.useSecureCookies`); `SameSite=Lax`, httpOnly. `advanced.cookiePrefix` changes the prefix; mirror it in `getSessionCookie`.
- **Session timing**: `expiresIn` 7 d, `updateAge` 1 d (expiry slides on use), `freshAge` 1 d (sensitive endpoints need a fresh session; `0` disables). `disableSessionRefresh` stops refreshes; `deferSessionRefresh` makes GET read-only (replicas).
- **Cookie cache** (`session.cookieCache: { enabled, maxAge: 300, strategy: "compact" | "jwt" | "jwe" }`) skips the DB on `getSession`, but **revoked sessions stay valid on other devices until `maxAge` expires**. Use `disableCookieCache: true` for critical checks.

Src: https://better-auth.com/docs/concepts/rate-limit · https://better-auth.com/docs/reference/security (CSRF, Trusted Origins) · https://better-auth.com/docs/concepts/cookies · https://better-auth.com/docs/concepts/session-management · `dist/api/middlewares/origin-check.mjs`

## 20. API-key plugin (summary; we may roll our own)

- **Setup**: in 1.7 the plugin ships separately as `@better-auth/api-key@1.7.15`. Server: `apiKey()` from `"@better-auth/api-key"`. Client: `apiKeyClient()` from `"@better-auth/api-key/client"`. Regenerate the schema afterwards.
- **Table `apikey`**: `configId`, `name`, `start`, `prefix`, `key` (**hashed**), `referenceId` (user or org id), `enabled`, `expiresAt`, `remaining`, `refillAmount`, `refillInterval`, `lastRefillAt`, `rateLimitEnabled`, `rateLimitTimeWindow`, `rateLimitMax`, `requestCount`, `lastRequest`, `permissions`, `metadata`, `createdAt`, `updatedAt`.
- **Ownership**: `references: "user"` (default) or `"organization"`; `configId` allows several key types.
- **API**: `auth.api.createApiKey({ body: { name, expiresIn, prefix, userId | organizationId, permissions, metadata } })` returns the plaintext key once. `auth.api.verifyApiKey({ body: { key, permissions? } })` returns `{ valid, error, key }`. Get, update, delete and list endpoints also exist.
- **Request handling**: the default header is `x-api-key` (change with `apiKeyHeaders`, or `customAPIKeyGetter` for `Authorization: Bearer`). `enableSessionForAPIKeys: true` lets a valid key act as a session. Per-key rate limiting is built in; keys are 64 chars plus the prefix; `disableKeyHashing` is strongly discouraged. `bearer()` is for *session* tokens, not API keys.
- **If we roll our own** (the brief's `api_keys`): store only a hash of a high-entropy key, show the key once, keep a short visible prefix for lookup, scope keys by `org_id`, and track `last_used_at`/`revoked_at`.

Src: https://better-auth.com/docs/plugins/api-key · https://better-auth.com/docs/plugins/api-key/reference · `@better-auth/api-key@1.7.15/dist/index.mjs` (apiKeySchema)

## 21. Gotchas checklist

1. `orm.drizzle.team` documents v1 RC. On 0.45.4 use `relations()`, `migrate(db, { migrationsFolder })` with the journal, and the default (not `relations-v2`) better-auth adapter.
2. The adapter schema object is keyed by **model name**, and fields resolve by **Drizzle property key**. A missing table or field fails validation, which runs in every environment and blocks all auth requests.
3. Set adapter `transaction: true`; the default is `false`.
4. `nextCookies()` goes **last**. Without it, `auth.api` sign-in/up in Server Actions sets no cookie, and RSCs can never write cookies.
5. In `proxy.ts`, `getSessionCookie` only checks that the cookie exists, and a `runtime` export throws. Re-check the session in every Server Action and Route Handler.
6. `requireEmailVerification` needs `sendVerificationEmail`, otherwise every sign-in is 403. Sign-up then returns `token: null`, and a duplicate email returns 200.
7. A custom `generateId` controls row IDs only. It makes invitations require a verified email unless that option is set explicitly. `"uuid"` on pg means the DB generates the id.
8. The `auth@1.7.15` CLI runs from `apps/web`, loads `.env`/`.env.local`, can't load a config that imports `server-only`, and overwrites the output file, so redo the timestamptz edits after each run.
9. drizzle-kit reads no `.env`, so use `process.loadEnvFile`. The 0.x migrator **skips migrations older than the last applied one**.
10. `db.execute()` returns a `QueryResult` (read `.rows`). Interpolated columns are table-qualified, which is invalid in `SET`. Use `tx` inside `db.transaction`.
11. `auth.api` calls are never rate-limited, and rate limiting is off outside production by default.
12. Install `@types/pg`, and pin all `better-auth`/`@better-auth/*` packages to one version.
