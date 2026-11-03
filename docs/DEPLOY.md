# Deployment overview

Nothing here is deployed. These are the prepared paths for when the founder chooses hosting. All
configuration is via environment variables documented in `.env.example`.

## Components

| Component | Local | Production |
|---|---|---|
| Web app + API (`apps/web`) | `pnpm dev` (Next.js on :3000) | Vercel (`vercel.json`) or any Node host; a worker container alongside |
| Worker (`apps/worker`) | started by `pnpm dev` | `apps/worker/Dockerfile` on Fly.io / Modal / a container host |
| Engine (`packages/engine`) | runs in-process in the worker | bundled in the worker image; CLI published to PyPI as `trove-integrity` |
| Database | embedded Postgres (`.data/`) | any `DATABASE_URL` (e.g. Neon), `sslmode=require` |
| Object storage | filesystem under `.data/` | S3/R2 via `S3_*` env vars |
| Email | `.data/mail/` + console | Resend via `RESEND_API_KEY` |
| Sandbox | local (dev) or Docker | Docker with gVisor, or a cloud sandbox (E2B) by key |

## Steps (when ready)

1. Provision Postgres; set `DATABASE_URL`. Run migrations: `pnpm --filter @trove/web db:migrate`.
2. Set `BETTER_AUTH_SECRET`, `NEXT_PUBLIC_SITE_URL` (your domain), and any provider keys.
3. Build and deploy the web app; deploy the worker container with the same `DATABASE_URL` and
   storage/LLM/sandbox env.
4. For the secure sandbox in production, run the worker on a host with Docker (and gVisor on
   Linux/WSL2). Never pass API keys into a sandbox.
5. Publish the certificate public key at `/.well-known/trove-keys.json` (served by the web app from
   `TROVE_CERT_SIGNING_KEY` / `TROVE_CERT_KEY_ID`).
6. Optional: set `RESEND_API_KEY`, `SENTRY_DSN`, `NEXT_PUBLIC_ANALYTICS_*`.

## Cost control

- LLM attacks stay off until `ANTHROPIC_API_KEY` **and** a positive `TROVE_MAX_COST_USD` are set.
  The cap is a hard per-run ceiling.
- Use `quick` for CI, `standard` by default, `deep` for certification.

## CI

`.github/workflows/ci.yml` runs lint, types, tests, the build, Playwright + axe, a secret scan, a
dependency audit and an SBOM. `nightly.yml` runs the fixture benchmark and opens a PR updating
`docs/benchmarks.md`. `release.yml` builds the engine distributions and container images on a tag
(publishing steps are disabled until enabled).
