---
name: repo-launch-kit
description: >-
  Brings a repository's public surface up to the standard of a well-known
  self-hosted project: README hero with one honest claim, checked badges, a
  sourced comparison table, FUNDING.yml, issue/PR templates,
  SECURITY/SUPPORT/CONTRIBUTING/CODE_OF_CONDUCT, social preview, curated-list
  eligibility. Use when preparing a repo to launch, open-source or release; before
  a Hacker News post; when a README is a feature dump, has badge spam, fake
  "coming soon" sections or missing community files.
compatibility: Works on any git repo. Needs python3 3.9+ for the checkers; gh CLI only for the optional remote checks.
metadata:
  category: documentation
  triggers: readme, launch kit, open source checklist, badges, funding yml, issue templates, contributing, awesome-selfhosted, community health, comparison table, awesome list
---

# Repo launch kit

Make a finished project *look* as finished as it is. Everything below is
mechanical enough to check, so check it — a README claim that a script can
disprove is worse than no claim.

Two rules outrank every other rule here:

- **No claim without a source.** Every badge must resolve, every table cell must
  be true of *this* repo today, every "coming soon" must have an issue number.
- **The README is for a stranger with 20 seconds.** They are deciding whether to
  run this on their machine. Answer that question first; history, architecture
  and philosophy go in `docs/`.

## Workflow

### 0. Audit before writing anything

```bash
python3 scripts/audit_repo.py . --json
```

It reports what exists, what is missing, what is broken (badge URLs that 404,
links to absent files, README claims contradicting the tree, oversized media) and
a 0–100 launch score with the specific gates still open. Fix the errors before
touching prose — the audit is the checklist, and re-running it is the definition
of done. For the meaning of every check id and how each is decided, read
[references/checks.md](references/checks.md).

### 1. Write the hero, then stop

Top of the README, in this order, nothing else:

1. Logo or wordmark (optional; see [references/branding.md](references/branding.md) for dark-mode logos and the social-preview image).
2. **One sentence** that says what the thing is and who it is for.
3. One claim, hard-linked to evidence in the repo.
4. Badges — max 5–7, all checked.
5. Demo media (delegate to the `repo-demo-capture` skill if there is none).
6. Quick start that actually works from a clean machine.

Draft it from `assets/readme/README.template.md`, which is annotated with what
each section is for and when to delete it. Do not fill every section — deleting
template sections is a normal and good outcome.

Sentence test for the hero: if you could paste the same sentence on a competitor's
README, it is too vague. "Self-hosted DCIM for homelabs and small server rooms"
is a hero. "A powerful, scalable, modern solution for infrastructure management"
is nothing.

### 2. Badges that survive being clicked

```bash
python3 scripts/check_readme.py README.md      # fetches badge endpoints too
```

Only emit a badge whose endpoint returns 200 with `"status":"passing"` (or a real
value). The canonical set: license, latest release, CI status, coverage, Docker
pulls/GHCR. Syntax, colour rules and URL-encoding gotchas are in
[references/badges.md](references/badges.md) — including how to build the
workflow badge when your workflow file lives in a subdirectory, which is the one
that people most often get wrong.

Delete badges you cannot pass. A red `build failing` badge is honest; a missing
badge is neutral; a fake-green badge is a trust defect.

### 3. Comparison table that does not embarrass you

Every row where you say "✅" for yourself must be true in the current release, and
every "❌" for a competitor must be verifiable from *their* public docs, with the
row linking to the source. State the date: "Feature matrix as of v1.8.0,
2026-12-22". Keep it to the 6–10 axes people actually choose on, and give the
competitor your respect — list what they are better at:

```markdown
| Capability | RackMap | NetBox | Snipe-IT |
| --- | :-: | :-: | :-: |
| Runs in one `docker compose up` | ✅ | ✅ | ✅ |
| Live SSH into a listed host | ✅ | ❌ [^1] | ❌ [^1] |
| DCIM: racks, patch panels, cabling | ✅ | ✅ [^2] | ❌ |

[^1]: Their docs describe no interactive terminal feature (NetBox features, accessed 2026-12-22).
[^2]: NetBox is stronger here — mature cable traces and power models; RackMap's rack view is newer.
```

Full wording rules, and when to use `docs/why-<project>.md` instead of an inline
table: [references/comparison-tables.md](references/comparison-tables.md).

### 4. Community-health files

```bash
python3 scripts/install_templates.py . --list        # what would be written
python3 scripts/install_templates.py . --only funding,security,issue-forms
```

Copies only files that do not already exist (never overwrites), from
`assets/templates/`: `FUNDING.yml`, `SECURITY.md`, `SUPPORT.md`,
`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `PULL_REQUEST_TEMPLATE.md`, and issue
forms (bug / feature / question). It exits 1 while any placeholder (`your-org`,
`TODO:`) survives, so a half-filled template cannot be committed by accident.
See [references/community-files.md](references/community-files.md) for
what each must contain to be taken seriously — notably a `SECURITY.md` with a
real intake channel and a response SLA, not boilerplate.

Then set the repo metadata, which no file can fix for you:

```bash
gh repo edit --description "..." --add-topic self-hosted --add-topic dcim \
  --enable-issues --enable-wiki=false --enable-discussions
```

Topics: **maximum 20**, lowercase, `^[a-z0-9][a-z0-9-]*$`, ≤50 chars — the words
people actually search with. Description: same voice as the hero sentence, and
under 160 characters so it survives being echoed to a search result.

### 5. Curated-list eligibility

If the goal is an `awesome-*` list or similar, treat it as an external gate with
documented rules and read [references/curated-lists.md](references/curated-lists.md).
The short version: the entry is usually expected to be submitted by *someone
other than the author*; the licence must be on their accepted list; the project
must genuinely run without a vendor SaaS; the entry is a single line in their
format, alphabetised in the right section; and marketing voice gets the PR
closed. Do not open that PR until `audit_repo.py` is clean and a stranger has
installed the thing from the README alone.

### 6. Link integrity across all of docs/

Broken internal links in `docs/*.md` are the most common thing a reviewer
notices and the easiest to prove wrong:

```bash
python3 scripts/check_readme.py README.md docs/*.md
```

It verifies that intra-doc anchors (`.md#section`) resolve — which
catches emoji-heading anchors like `#-why-rackmap`, a classic silent break: emoji
do not survive GitHub's slug algorithm.

### 7. Verification gate

Nothing is done until this passes:

```bash
python3 scripts/audit_repo.py . --min-score 85 --fail-warnings
python3 scripts/check_readme.py README.md docs/*.md --strict
```

Then two human checks no script can do: read the README on a phone, and have a
fresh account (or a friend) install from the README exactly as written. Paste
errors they hit back into the Quick Start.

## Anti-patterns (all of these have sunk a launch)

| Anti-pattern | Why it hurts | Do instead |
| --- | --- | --- |
| 14 badges before the first sentence | Reads as insecurity, half are usually broken | 5 max, all verified |
| "Why X vs everyone else is wrong" table | Attracts arguments, not users | Factual matrix + sources + their strengths |
| Feature list with no screenshot per feature | Unverifiable claims | One claim one proof; demo reel up top |
| `Quick start: see docs` | Kills the 20-second reader | 5 copy-pasteable lines that work |
| "Coming soon" section | Signals unfinished | Issue links, or nothing |
| Changelog in the README | Rot within two releases | `CHANGELOG.md` + latest release badge |
| Screenshots of a seeded demo that hides it is seeded | Feels like a lie when users hit empty state | Say "demo data: `make seed`" |
| License badge that contradicts `LICENSE` | Legally alarming | Fix one of them immediately |

## Reference files

- [references/checklist.md](references/checklist.md) — the full T0-5 items as a
  tick-list with pass criteria, in execution order, with the command per item.
- [references/checks.md](references/checks.md) — every `audit_repo.py` check id,
  how it is decided, and how to satisfy it.
- [references/badges.md](references/badges.md) — shields.io syntax, verified
  badge recipes, and the endpoints that do not exist.
- [references/branding.md](references/branding.md) — logo/dark-mode handling and
  the 1280×640 social preview image.
- [references/community-files.md](references/community-files.md) — content
  standards for FUNDING/SECURITY/SUPPORT/CONTRIBUTING/COC/PR template; topics.
- [references/curated-lists.md](references/curated-lists.md) — awesome-* entry
  format, submission etiquette, the pre-flight list.
- [references/comparison-tables.md](references/comparison-tables.md) — sourcing
  rules, footnote patterns, when to move the table to `docs/`.
