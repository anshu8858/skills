# `audit_repo.py` check reference

`python3 scripts/audit_repo.py [repo] [--json] [--min-score N] [--fail-warnings]
[--only hero,trust] [--offline] [--sort severity|group]`

Exit codes: `0` ready · `1` not ready · `2` bad usage. Score is weighted:
`earned/possible` minus `2.2 × Σ(weight × severity)`, clipped to 0–100. Errors
are expensive on purpose — 65 passing checks and one broken doc link still reads
as an abandoned project to a stranger, so the number should too.

`--offline` skips every network check and records `external-offline` so a passing
run in CI can never be mistaken for a fully-checked run.

## hero

| id | sev | Decided by | Satisfy it |
|---|---|---|---|
| `readme-missing` | error | case-insensitive `README*` at repo root | add one |
| `readme-too-long` / `readme-near-cap` | warn | >125 000 chars / >100 000 | GitHub caps markdown at 125k chars; move prose to `docs/` |
| `readme-truncated` / `readme-near-cap` | error | >500 KiB | GitHub renders only the first **500 KiB** of a README — content past that is invisible, not "folded" |
| `hero-missing` | error | first non-badge, non-heading, non-image paragraph | open with "what it does", not "born from a hackathon" |
| `hero-vague` | warn | hero contains `<placeholder>`, `TODO`, `...`, or is <40 chars | write the sentence a stranger needs |
| `hero-verbose` | warn | hero >160 chars | the GitHub About field is the same sentence; keep both short |
| `superlatives` | note | best/simplest/ultimate/seamless/powerful/blazing cutting-edge | replace with a number or delete |
| `quickstart-missing` | error | `Quickstart\|Quick Start\|Getting Started\|Install\|Installation\|Run` heading | put it in the first 60 lines |
| `quickstart-buried` | warn | that heading appears after 40% of the file | move it up; architecture after |
| `quickstart-no-code` | error | no fenced block between the heading and the next `##` | it must be copy-pasteable |
| `quickstart-thin` | warn | the block has <2 non-empty lines | one command plus one expected output line |
| `no-visuals` | error | README embeds no image | real screenshots of a seeded app |
| `no-motion` | warn | no GIF/`<video>`/poster link | one GIF, see the demo-capture skill |

## identity

| id | sev | Decided by | Satisfy it |
|---|---|---|---|
| `license-missing` | error | `LICENSE`/`LICENCE` at root | add the full text |
| `license-stub` | error | file <600 bytes | paste real text, not a link |
| `license-unknown` | warn | SPDX id not recognised | use a standard licence |
| `license-mismatch` | error | README licence badge text vs `LICENSE` contents | fix whichever is wrong; a contradictory badge is worse than none |
| `placeholder-links` | error | `URL_NAME_HERE`, `your-org`, `example.com/YOUR`, `octocat`, `TBD` | template placeholders are a documented rejection reason for curated lists |
| `packagejson-invalid` | error | `package.json` parses as JSON | obvious, but it happens |
| `version-drift` | warn | workspace `package.json` versions disagree | one source of truth |
| `tag-version-mismatch` | error | newest `vX.Y.Z` tag vs manifest `version` | `npm version` then push the tag |
| `no-version-tags` | warn | no semver tags | tag a release; "latest" badges need it |

## trust

| id | sev | Decided by | Satisfy it |
|---|---|---|---|
| `badges-failing` | error | HTTP fetch of each shields endpoint; not 200 or `"invalid"`/`"unknown"` | delete the badge or fix the repo setting |
| `badge-spam` | warn | >8 badge images | three to six |
| `contrib-*`, `security-no-channel` | error | no `security@` email, `private vulnerability reporting`, `/security/advisories`, or PGP mention in `SECURITY.md` | give a real private channel — a GitHub issue is not one |
| `security-no-sla` | warn | no day/hour commitment | "we respond within 3 days, ship a fix within 30" |
| `funding-missing` / `funding-empty` / `funding-placeholder` | warn/note/error | file existence / only-commented keys / `your-` style values | keep only channels you will really use; `community_bridge` is retired (2024) — it is a silent no-op |
| `issue-templates-missing` / `issue-config-invalid` / `issue-form-invalid` | warn/error/error | files exist; `config.yml` has `contact_links`/blank_issues; each form has `body` and `api`-safe keys | GitHub silently ignores malformed forms — they simply never appear |
| `ci-missing` / `ci-not-triggered` | warn | no `.github/workflows/*.yml` / file has no `on:` push+pull_request | a workflow that never runs is a badge that lies |
| `dependabot-missing` | note | no `dependabot.yml`/`renovate.json` | 10 lines, and reviewers look for it |
| `compose-unpinned` | warn | `image: x:latest` in compose files | pin; `:latest` in a self-hosted README is how people get broken upgrades |
| `env-example-missing` | warn | no `.env.example`/`config.example.*` when a `.env*` is referenced | commit an example with fake values |
| `gh-description` / `gh-description-long` / `gh-topics` / `gh-topic-cap` / `gh-topic-format` / `gh-issues` / `meta-unreadable` | mixed | `gh repo view --json` | description ≤160 chars; topics **max 20** (verified cap), `^[a-z0-9][a-z0-9-]*$`, ≤50 chars |

## media

| id | sev | Decided by | Satisfy it |
|---|---|---|---|
| `media-missing` | error | referenced local file absent | run `verify_media.py --readme README.md` |
| `media-github-cap` | error | any embedded image >10 MB | GitHub rejects the upload outright |
| `gif-heavy` | error | embedded GIF >5 MB | see `gif-quality.md`: cut frames, not budget |
| `media-total-heavy` | warn | sum of README media >12 MB | a page full of images bounces slow readers |

## docs / contribute / release

`links-broken`, `anchors-broken`, `links-root-relative`, `docs-dir-missing`,
`docs-index`, `docs-orphans`, `changelog-missing`, `changelog-no-dates`,
`changelog-unstructured`, `pr-template-missing`, `no-comparison`,
`comparison-bias`, `external-offline`. Anchor slugs follow GitHub's own
algorithm (lowercase, spaces→`-`, punctuation dropped, underscore kept, emoji
collapse to a gap and arrive percent-encoded), and the checker accepts slug
variants so it does not shout at emoji headings — treat `anchors-broken` as real.

## Reading the score honestly

- **0 errors required before publishing.** Everything else is a judgement call.
- 90+ with only notes: ship it.
- 75–90: fine for a repo people find through docs; fix before a HN/Reddit post.
- <75 or any error: the launch post will be about the README, not the product.
- The score is not a grade of the *software*; it measures whether a stranger can
  evaluate the software in a minute.
