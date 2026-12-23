# anshu/skills

Two Agent Skills that turn "this repo is not ready to show anyone" into a repo
that is. Both work on **any** repository, in any language, with no framework and
no account.

[![CI](https://github.com/anshu8858/skills/actions/workflows/validate.yml/badge.svg)](https://github.com/anshu8858/skills/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue?logo=python&logoColor=FCE6CC)
![Node 18+](https://img.shields.io/badge/node-18%2B-339933?logo=node.js&logoColor=white)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-spec--conformant-6f42c1)](https://agentskills.io/specification)

![The two skills' pipelines: repo-launch-kit runs audit_repo.py, install_templates.py and check_readme.py into the README and .github files; repo-demo-capture runs capture.mjs, optimize_images.sh, make_gif.sh and verify_media.py into README media](docs/assets/hero.png)

## Quick start

```bash
# score any repository's launch readiness, right now, without installing
git clone --depth 1 https://github.com/anshu8858/skills.git /tmp/skills
python3 /tmp/skills/skills/repo-launch-kit/scripts/audit_repo.py ~/src/my-project

# load both skills into the current project for your agent
npx skills add /tmp/skills
```

`audit_repo.py` prints a 0-100 score with a gap list labelled by who has to fix
each item (README owner, infrastructure, code). It never blocks a release; it
tells you what is missing, in the order a first-time visitor notices it.

## Install the skills

```bash
# both skills, into the current project's agent directory
npx skills add anshu8858/skills

# one skill, user-level, no prompt
npx skills add anshu8858/skills@repo-launch-kit -g -y

# no Node tooling at all
curl -fsSL https://raw.githubusercontent.com/anshu8858/skills/main/install.sh | bash

# or symlink the two directories; the spec is a directory format, not a registry
git clone https://github.com/anshu8858/skills.git ~/src/anshu-skills
ln -s ~/src/anshu-skills/skills/repo-launch-kit ~/.agents/skills/repo-launch-kit
ln -s ~/src/anshu-skills/skills/repo-demo-capture ~/.agents/skills/repo-demo-capture
```

`@anshu8858/skills` is packaged for `npm install -D` on top of that, so
`npx skills sync` can link it out of `node_modules` - see
[CHANGELOG.md](CHANGELOG.md) for the current version, since the npm publish
happens from a release rather than from a commit. Every option, plus how skills
are loaded by VS Code Copilot, Claude Code, Codex and Cursor, is in
[docs/publishing.md](docs/publishing.md).

**Reload the agent after installing** (VS Code: `Developer: Reload Window`). The
skill directories are scanned at start-up, not on file change.

## The two skills

| Skill                                              | What it does                                                                                                                                                                                           | Reach for it when                                                               |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| **[repo-demo-capture](skills/repo-demo-capture/SKILL.md)**   | Turns a running app into README-ready media: crisp screenshots plus a scripted demo reel exported as WebM and a GIF shrunk through an ffmpeg palette ladder until it fits GitHub's 10 MB image limit.  | "screenshot coming soon", a stale PNG, or a launch post with nothing to look at  |
| **[repo-launch-kit](skills/repo-launch-kit/SKILL.md)** | Audits and repairs a repo's public surface: README hero, verified badges, sourced comparison table, `FUNDING.yml`, issue/PR templates, `SECURITY.md`, `SUPPORT.md`, `CONTRIBUTING.md`, social preview, curated-list eligibility. | before a launch, a Hacker News post, or an awesome-list PR                       |

Both ship executable scripts that do the mechanical part, so the agent spends
its judgement on the copy instead of guessing `ffmpeg -vf` flags or hand-editing
issue-form YAML.

## How this differs from the alternatives

Feature comparison here is about *who does the work*, checked against each
project's own documentation as of 2025-12. ⚠ means "partly, and it depends on
your setup".

| Capability                                            | This repo | [`skills` CLI](https://www.npmjs.com/package/skills) | Hand-written `SKILL.md` | Awesome-list README boilerplate |
| ----------------------------------------------------- | --------- | ---------------------------------------------------- | ----------------------- | ------------------------------- |
| Installs skills into every agent directory             | ⚠ delegates, plus its own `add` | ✅ its core job, 20+ agents       | ❌ you copy directories    | ❌ not a skill installer          |
| Checks `SKILL.md` against the Agent Skills spec         | ✅ `validate_skills.py --strict` in CI | ⚠ validates what it installs, not your repo | ❌                        | ❌                                |
| Audits a *repository's* launch readiness               | ✅ scored, weighted, owner-labelled   | ❌                                                | ❌                        | ⚠ a checklist you apply by hand   |
| Verifies badge endpoints actually return JSON           | ✅ fetches each `shields.io` `.json`  | ❌                                                | ❌                        | ❌ copy-pasted, often stale       |
| Produces a GIF inside GitHub's 10 MB markdown limit     | ✅ palette ladder + `--max-bytes`     | ❌                                                | ❌                        | ❌                                |
| Refuses to submit AI-authored PRs to curated lists      | ✅ stops at a draft for a human       | ·                                                 | —                         | ❌ silent, which is how accounts get banned |
| Stronger at                                             | nothing here - install skills        | **distribution across many agents and registries** | **your own niche workflow, no dependency** | **an exhaustive per-category list of tools** |

If you only want skills delivered into five editors at once, use the `skills`
CLI - this repo's install instructions tell you to. What this repo adds is the
auditing and media pipeline, which no installer has a reason to own.

## Layout

```text
skills/
  repo-demo-capture/
    SKILL.md               instructions the agent loads
    scripts/               capture.mjs, make_gif.sh, optimize_images.sh, verify_media.py, ...
    references/            step-file schema, GIF quality ladder, tooling notes
    assets/                steps.example.json
  repo-launch-kit/
    SKILL.md
    scripts/               audit_repo.py, check_readme.py, install_templates.py
    references/            checklist, checks, badges, branding, community-files,
                           curated-lists, comparison-tables
    assets/templates/      .github/{FUNDING,SECURITY,SUPPORT,...}, CONTRIBUTING, CoC
    assets/readme/         README.template.md
scripts/
  validate_skills.py       spec compliance for the whole repo (--strict in CI)
  new_skill.py             scaffold a skill that validates on day one
bin/cli.mjs                install / list / validate / audit / index (no dependencies)
docs/
  README.md                which doc to read
  authoring.md             how to write a skill that agents actually load
  publishing.md            install paths + npm/pnpm/Bun publishing, verified
docs/assets/hero.png       the diagram above; regenerated by docs/assets/make_hero.py
.github/                   issue forms, PR template, FUNDING, SECURITY, CI
SKILL_INDEX.yml            generated metadata; do not hand-edit
```

`skills/<name>/` is the layout both the
[skills-npm](https://github.com/antfu/skills-npm) convention and `skills sync`
auto-discover, so a third skill needs no registry file.

## What these skills will not do for you

- **They will not submit to awesome lists on your behalf.**
  [awesome-selfhosted's contribution rules](https://github.com/awesome-selfhosted/awesome-selfhosted-data/blob/master/CONTRIBUTING.md)
  refuse AI/LLM-authored submissions and require an attestation an agent cannot
  honestly tick. `repo-launch-kit` drafts the entry and the PR text; a human
  reads, attestates and submits.
- **`check_readme.py` cannot judge writing.** It finds broken links, dead badge
  endpoints, missing alt text and ragged tables. "This README is boring" is
  still a human problem.
- **A generated `SECURITY.md` is a template until you set the real SLA and
  escalation contact.** `install_templates.py` exits non-zero while `TODO:`
  placeholders remain, so a placeholder cannot ship silently.
- **`docs/assets/hero.png` is the honest visual for *this* repo.** It has no UI
  to screenshot. For a product with one, `repo-demo-capture` captures the real
  thing, which beats any diagram.

## Development

```bash
node bin/cli.mjs validate --strict      # spec compliance + every script's --help
node bin/cli.mjs index --write          # regenerate SKILL_INDEX.yml after edits
python3 docs/assets/make_hero.py --check  # the diagram is generated, not painted
node bin/cli.mjs audit . --offline      # this repo's own launch-readiness score
python3 scripts/new_skill.py my-skill --scripts
```

[docs/authoring.md](docs/authoring.md) is the standard those checks enforce, with
the reasons attached. [CONTRIBUTING.md](CONTRIBUTING.md) covers branch and PR
flow; [LICENSE](LICENSE) is MIT; [CHANGELOG.md](CHANGELOG.md) records versions.

## Related

- [Agent Skills specification](https://agentskills.io/specification) - the format
- [antfu/skills-npm](https://github.com/antfu/skills-npm) - the packaging convention
- [vercel-labs/skills](https://github.com/vercel-labs/skills) - the `skills` CLI
  and [skills.sh](https://skills.sh/)
