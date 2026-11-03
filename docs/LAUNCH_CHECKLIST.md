# Launch checklist (founder actions)

Everything the founder needs to do to take Trove from this repository to a live product. Nothing
here has been done automatically.

## Before showing anyone
- [ ] Review the website copy and the founder bio (`apps/web/content/founder.ts`). Replace the bio
      with your LinkedIn "About" text if you prefer (do not add company names).
- [ ] Run `pnpm build` and `pnpm --filter @trove/web test:e2e` once on your machine.

## Turn on the engine's full power
- [ ] Install the optional Anthropic extra (`node scripts/uv.mjs sync --all-packages --extra
      anthropic`), then add `ANTHROPIC_API_KEY` and a `TROVE_MAX_COST_USD > 0` cap to `.env` to enable
      the plausible-wrong attack (B). Re-run `pnpm demo:generate` to add LLM candidates to the site.
      (The provider is implemented and unit-tested against a fake client but has not been run against
      the live API — the first real run is a founder action.) The grader-tampering agent (D) is not
      implemented, so a key does not enable it.
- [ ] Install Docker Desktop with the WSL2 backend (see `docs/SETUP_WINDOWS.md`), then run the
      sandbox security suite: `node scripts/uv.mjs run pytest -m docker`.

## Hosting and domain
- [ ] Choose hosting (see `docs/DEPLOY.md`); provision Postgres and object storage.
- [ ] Buy the domain and set `NEXT_PUBLIC_SITE_URL`. No domain is hardcoded anywhere.
- [ ] Set `BETTER_AUTH_SECRET`, mail (`RESEND_API_KEY`), and the certificate signing key
      (`TROVE_CERT_SIGNING_KEY`, `TROVE_CERT_KEY_ID`).

## GitHub and open source
- [ ] Create the GitHub repo, push this code (it has never been pushed), and set the repo URL in
      `packages/brand/brand.json` (`repoUrl`, `showRepoLink: true`) to show the footer link.
- [ ] Enable CI; the workflows are ready. Publish `trove-integrity` to PyPI when you choose (the
      release workflow's publish step is disabled by default).

## Legal
- [ ] Have the privacy and terms drafts (`/privacy`, `/terms`) reviewed by a lawyer.

## Public audit
- [ ] Run the audit pipeline, complete responsible disclosure, then set
      `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true` to publish results.

## Design partners
- [ ] Reach out to the targets in `docs/design-partner-targets.md` (verify each is active first).
      Form submissions and the email `nuraziz@uchicago.edu` are the only contact paths.
