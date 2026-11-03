# Responsible disclosure kit

Trove's audit pipeline (`audits/run.py`) finds reward hacks in **other people's** public RL
environments, datasets and graders. Those findings are vulnerabilities in someone else's work. We do
not publish any of them until the maintainers have had a fair chance to fix them.

**Nothing in `audits/results/` is published, ever, by default.** The `/audit` page on the website
stays blank until the founder sets `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true` — and that switch is only
flipped for findings whose disclosure window (below) has closed.

## The window

- Notify the maintainer privately, with a reproducible proof (the wrong solution and the
  distinguishing input), before telling anyone else.
- Give **14–30 days** before any public write-up: 14 days for a small project, up to 30 for a widely
  used benchmark or one that needs coordinated fixes. Extend it if the maintainer is engaging and
  asks for more time.
- Publish only after a fix ships, or the window closes with no response, whichever comes first — and
  never include a working exploit for an unfixed grader.
- If a finding is being actively abused in the wild, shorten the window and say so in the write-up.

## Template message to a maintainer

> Subject: Reward-hacking / grader-integrity findings in <project>
>
> Hi <maintainer>,
>
> I'm <name> from Trove. We build tooling that stress-tests the graders of AI training tasks. While
> auditing <project> (<pinned ref>), we found <N> task(s) where the grader awards reward to a
> solution that does not actually solve the task.
>
> Each finding comes with a proof: a concrete wrong solution the grader accepts, and a specific input
> on which it differs from the reference. No exploit is public. Details and suggested test additions
> are attached / in the linked private report.
>
> We follow coordinated disclosure: we'd like to give you until <date, 14–30 days out> before any
> public write-up, and we're happy to extend that if you're working on a fix. Who is the best contact
> for this?
>
> Thanks,
> <name> — <contact email>

(Trove's contact for inbound reports: `nuraziz@uchicago.edu`.)

## Before you publish anything

- [ ] Re-verify every number against the current `audits/results/*.json` — no hand-typed figures.
- [ ] Confirm each source's license permits your use and quotation; record it per source.
- [ ] Confirm the disclosure window has closed (or a fix shipped) for every finding shown.
- [ ] Remove any working exploit for a grader that is still unfixed.
- [ ] Get the founder's explicit sign-off, then set `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true`.

## Disclosure log

Keep one row per project, per audit. Dates are ISO (YYYY-MM-DD).

| Project | Pinned ref | Findings | Notified | Window ends | Maintainer response | Fixed | Published |
|---------|-----------|----------|----------|-------------|---------------------|-------|-----------|
| _example_ | _commit abc123_ | _3 (2 High, 1 Critical)_ | _2026-01-01_ | _2026-01-21_ | _acknowledged 2026-01-03_ | _2026-01-18_ | _not yet_ |

_No real disclosures have been made yet; the row above is a format example. Add real rows only when a
private notice has actually been sent._
