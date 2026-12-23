# Launch checklist (execution order)

Work top to bottom. Each item has a pass criterion you can check without opinion,
and the command that checks it. Do not reorder: fixing the hero after the badges
means re-checking the badges, and writing community files before the audit means
writing them for the wrong project.

`KIT` below is this skill's directory.

## Stage 1 — truth surface (must be error-free)

| # | Item | Pass criterion | Command |
|---|---|---|---|
| 1 | Audit | 0 errors | `python3 $KIT/scripts/audit_repo.py . --json` |
| 2 | `LICENSE` exists, not a stub, matches README badge | `license-missing`/`license-stub`/`license-mismatch` pass | auditor `identity` group |
| 3 | Quick start has runnable code in the first third | `quickstart-no-code` passes | auditor `hero` group |
| 4 | Hero sentence: ≤160 chars, no superlative, states what it does | `hero-vague`/`hero-verbose`/`superlatives` pass | auditor `hero` group |
| 5 | No template placeholders (`URL_NAME_HERE`, `your-org`, `TODO`) | `placeholder-links` passes | auditor `identity` group |
| 6 | Every internal link + heading anchor resolves | `links-broken`/`anchors-broken` pass | `python3 $KIT/scripts/check_readme.py README.md` |
| 7 | Every badge returns HTTP 200 *and* is green/orange-by-design | `badges-failing` passes | auditor `trust` group (drop `--offline` to run it) |
| 8 | License badge agrees with `LICENSE` contents | `license-mismatch` passes | auditor |

## Stage 2 — the first screen

| # | Item | Pass criterion |
|---|---|---|
| 9 | Real product visual above the fold (screenshot or GIF) | `no-visuals` passes |
| 10 | GIF ≤5 MB, >1 frame, not HTML masquerading | `verify_media.py` clean, `gif-heavy` passes |
| 11 | Motion present (one GIF is enough) | `no-motion` passes |
| 12 | Alt text on every image, non-empty and descriptive | `verify_media.py --readme README.md` clean |
| 13 | README under 125 000 characters and under 500 KiB of rendered head | `readme-too-long`/`readme-truncated` pass |
| 14 | Quick start fits without scrolling on a laptop | human check, 1440×900 |

## Stage 3 — community surface

| # | Item | Pass criterion |
|---|---|---|
| 15 | `CONTRIBUTING.md` says how to run checks locally | `contrib-no-verify` passes |
| 16 | `SECURITY.md` with a private channel **and** response times | `security-no-channel`/`security-no-sla` pass |
| 17 | `SUPPORT.md` (this is what the community-health profile counts) | present |
| 18 | `CODE_OF_CONDUCT.md` | present |
| 19 | `.github/FUNDING.yml` with ≥1 real, non-placeholder entry | `funding-empty`/`funding-placeholder` pass |
| 20 | Issue forms (`config.yml` + at least one form) validate | `issue-form-invalid`/`issue-config-invalid` pass |
| 21 | `PULL_REQUEST_TEMPLATE.md` mentions how to verify | `pr-template-missing` passes |
| 22 | GitHub description set, ≤160 chars, topics ≤20 and valid | `gh-description`/`gh-topic-cap`/`gh-topic-format` pass |
| 23 | Social preview image, 1280×640, ≤1 MB, readable at chat-card size | human check in a link-preview simulator |
| 24 | CI workflow triggers on push + pull_request | `ci-not-triggered` passes |

Install the boilerplate without clobbering anything real:

```bash
python3 $KIT/scripts/install_templates.py . --list
python3 $KIT/scripts/install_templates.py . --only funding,security,support,issue-forms,pr
```

It refuses to overwrite existing files; read the diff it prints instead of
force-installing, because an existing `SECURITY.md` that names a real PGP key is
worth more than any template.

## Stage 4 — differentiation

| # | Item | Pass criterion |
|---|---|---|
| 25 | Comparison table exists **only if** you can source every cell | `comparison-bias` passes |
| 26 | Every cell has a footnote reachable in one click | `check_readme.py` anchor check |
| 27 | `CHANGELOG.md` dated, Keep a Changelog shape | `changelog-*` pass |
| 28 | Latest tag matches `package.json`/`pyproject.toml` version | `tag-version-mismatch` passes |

## Stage 5 — distribution

| # | Item | Pass criterion |
|---|---|---|
| 29 | `docs/` has an index and no orphans | `docs-index`/`docs-orphans` pass |
| 30 | Compose images pinned by digest or version, not `:latest` | `compose-unpinned` passes |
| 31 | Curated-list entry drafted, 250-char description verified, **submitted by a human** | see [curated-lists.md](curated-lists.md) |
| 32 | Release created with notes and assets attached | `no-version-tags` passes |

## Sign-off

```bash
python3 $KIT/scripts/audit_repo.py . --min-score 85 --fail-warnings
python3 $KIT/scripts/check_readme.py README.md docs/*.md
python3 $KIT/../repo-demo-capture/scripts/verify_media.py . --readme README.md --strict
git ls-files | wc -l   # did you actually commit all of it?
```

Score above 85 with zero warnings is the bar for posting publicly. 70–85 is fine
to *use*; below 70 the README is the problem, not the badge row.
