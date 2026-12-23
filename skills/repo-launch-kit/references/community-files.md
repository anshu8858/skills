# Community files: content standards

Templates live in `assets/templates/.github/`. `install_templates.py` copies them
without overwriting. Nothing here is worth adding until it is *true of your repo*
— a generic `CODE_OF_CONDUCT.md` nobody signed and a `SUPPORT.md` pointing at a
mailbox you never read are negatives, because the first person who tests them
finds out.

GitHub's community-health profile counts: `README.md`, `CONTRIBUTING.md`,
`LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SUPPORT.md`, `FUNDING.yml`,
issue templates, PR templates, and the repo description + topics. Missing files
are visible in Settings → Community Standards, so fill them deliberately.

## `.github/FUNDING.yml`

Exact location: `.github/FUNDING.yml` (also accepted at repo root, or in the
org-level `.github` repo). Live keys — anything else is ignored:

`github`, `patreon`, `open_collective`, `ko_fi`, `tidelift`, `liberapay`,
`issuehunt`, `otechie`, `lfx_crowdfunding`, `polar`, `buy_me_a_coffee`,
`thanks_dev`, `custom`

`community_bridge` was **retired in 2024**: keeping it buys nothing and signals
the file was copied from a stale blog post.

Rules:

- At least one key with a real value. All-commented is worse than no file: the
  Sponsor button appears and leads nowhere.
- No placeholder handles (`your-user`). `audit_repo.py` fails this.
- `custom:` takes a list of HTTPS URLs — your own donation page is legitimate and
  avoids platform fees.
- List only models you will honour. A `tidelift:` you cannot answer is a
  commercial-relationship dead end in public.

```yaml
github: [actual-handle]
custom:
  - https://example.com/donate
```

## `SECURITY.md`

Must contain, concretely:

1. A **private** intake channel — `security@` address you read, GitHub private
   vulnerability reporting, or a PGP key with the fingerprint also published in
   the repo (not just in the markdown that an attacker also reads).
2. Response timings. Ours: acknowledge in 3 days, fix or decline with reasons in
   30 days. Adjust to what you will meet; missing them is `security-no-sla`.
3. What a report should include (version, config, minimal repro).
4. **A no-legal-action pledge** for good-faith research. Without it, researchers
   stay away and bugs arrive as zero-days.
5. Scope: what is *not* a vulnerability (a version you do not support, a design
   choice, docs wording).

Do not say "open an issue and label it security". That is a public disclosure.

## `SUPPORT.md`

Three lines is enough: where to ask questions (Discussions/Matrix/Slack), what a
commercial option is if any, and that GitHub issues are for bugs and features
only. Its real job is to stop support traffic from colonising the issue tracker.

## `CONTRIBUTING.md`

The only part reviewers read is "how do I get green locally". Required:

- exact install + run commands (the same ones the README quick start uses)
- the exact commands CI runs, so local and CI agree
- branch/commit conventions in one sentence each, link to the guide rather than
  pasting it
- how a change gets reviewed, roughly how long that takes, and what gets refused
- a "first PR" sized suggestion (a good issue label does this better than prose)

Anti-patterns: a 400-line style essay duplicating the linter (the linter wins, so
point at it), a CLA/DCO demand buried at the bottom (put it third line if you
need one), and "PRs are welcome" with no CI, no review history, and 90 open issues.

## `CODE_OF_CONDUCT.md`

Use the Contributor Covenant text unmodified, fill contact details, and use a
real reporting channel — an address a named person reads, plus an alternative if
that person is the subject of a report. Forking the wording invents liability.

## `PULL_REQUEST_TEMPLATE.md`

A checklist the author can actually tick, mirroring CI:

```markdown
- [ ] `npm test` passes locally
- [ ] `npm run lint` passes
- [ ] docs/README updated for behaviour changes
- [ ] breaking change noted, with migration snippet
Fixes #
```

Anything not mechanically verifiable belongs in the contributor guide, not here.
Honoured from root, `.github/`, or `docs/`.

## Issue forms (`.github/ISSUE_TEMPLATE/*.yml`)

Forms beat markdown templates because they *collect* structure. Requirements that
GitHub enforces silently (a bad form simply never appears — that is what
`issue-form-invalid` catches):

- top-level `name`, `description`, `labels`, and a non-empty `body` list
- valid `type:`/`id:` per item; `validations.required: true` needs
  `min`/`max` on text items
- `multiple: true` requires `options`
- `config.yml`: `blank_issues_enabled` plus `contact_links` (`name`, `url`,
  `about`) — this is where support questions go instead of issues
- one question per `input`; put reproducing-version fields first, because that is
  the field people skip

## Repo description + topics

- Description ≤160 chars, same voice as the README hero, and it must say what
  the thing *does*: "Backup for files and dirs to S3/SSH with cron scheduling"
  beats "A beautiful backup solution".
- Topics: **maximum 20** (verified cap), each ≤50 chars, `^[a-z0-9][a-z0-9-]*$`,
  lowercase. Choose the words an operator searches: `backup`, `s3`, `cron`,
  `docker-compose`, `self-hosted` — not your own coinages.
- Keep `gh repo edit --about ... --add-topic ...` reproducible by committing a
  `scripts/set_meta.sh`, otherwise the metadata silently drifts on a rewrite.
