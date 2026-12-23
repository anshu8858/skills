# Documentation

Three pages, each answering a different question. Read the one that matches
yours; they deliberately do not overlap.

| Page                                       | Read it when                                                                   | You are            |
| ------------------------------------------ | ------------------------------------------------------------------------------ | ------------------ |
| [publishing.md](publishing.md)             | you want to install these skills, publish your own, or wire publishing into CI | installing/shipping |
| [authoring.md](authoring.md)               | you are writing or changing a `SKILL.md`, or the validator rejected something   | contributing         |
| The [README](../README.md) instead         | you want to know what the two skills do and get running in one command          | evaluating           |

## Layout of a skill

```text
skills/<name>/
  SKILL.md          cheap to load: frontmatter only until the agent chooses it
  references/*.md   loaded one at a time, mid-task, when a step needs detail
  scripts/*         executed, never read; the part with the flag semantics
  assets/*          copied verbatim into your repo (templates, sample inputs)
```

`docs/` at this repository's root is for **people maintaining the skills**.
Everything an **agent** needs lives inside `skills/<name>/`, because that is the
only directory an installer copies. If you catch yourself writing agent guidance
in here, it belongs in a `references/` file.

## Scripts, run directly

Every script has `--help` and exits 0 for pass, 1 for fail, 2 for usage, so you
can use one without the skill loaded:

| Script                                                            | What it answers                                                      |
| ----------------------------------------------------------------- | -------------------------------------------------------------------- |
| `skills/repo-launch-kit/scripts/audit_repo.py`                    | "is this repo ready to show anyone?" - score plus an owner-labelled gap list |
| `skills/repo-launch-kit/scripts/check_readme.py`                  | "does this README have dead links, dead badges or missing alt text?"  |
| `skills/repo-launch-kit/scripts/install_templates.py`             | "give me the community files without overwriting the ones I edited"   |
| `skills/repo-demo-capture/scripts/capture.mjs`                    | screenshots and scripted flows through Playwright                     |
| `skills/repo-demo-capture/scripts/make_gif.sh`                    | "shrink this under N bytes so GitHub will render it"                  |
| `skills/repo-demo-capture/scripts/verify_media.py`                | "would this pass GitHub's limits, and is every image described?"      |
| `scripts/validate_skills.py` / `scripts/new_skill.py`             | repository level: validate all skills, scaffold a new one             |
