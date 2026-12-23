# Writing a skill here

A skill is a directory with a `SKILL.md` whose frontmatter tells an agent *when*
to load it and whose body tells it *what to do*. Everything else — `scripts/`,
`references/`, `assets/` — exists so the body can stay short.

This document is the standard the validator enforces. Read
[the spec](https://agentskills.io/specification) too; this one is the practical
version with the reasons attached.

## The one constraint that shapes everything

Before an agent loads a skill it sees **only `name` and `description`**. Not the
body, not the scripts. So:

- `description` must contain both *what it does* and *when to use it*, including
  the words a user would actually type. A description that only describes
  ("helps with documentation") never gets loaded; one that names triggers ("use
  when a README needs a demo GIF") does.
- Keep it under ~500 characters. `--strict` fails above that. The limit in the
  spec is 1024, but descriptions are injected into every session's system prompt,
  so a long one costs tokens on tasks that never use the skill.
- `name` must equal the directory name: `[a-z0-9-]`, ≤64 chars, no underscores.
  A mismatch makes the skill fail to load in strict hosts, silently.

Only these six frontmatter keys are legal: `name`, `description`,
`compatibility`, `allowed-tools`, `license`, `metadata`. Adding `version`,
`author` or `tags` because they seem sensible gets the skill rejected. Version
and author information belong in the repo (`package.json`, git history).

`compatibility` is ≤500 chars and states what must exist for the skill to work
(runtime, binaries, network). `allowed-tools` is space-separated, not a list, if
you use it at all.

## Layout

```
my-skill/
├── SKILL.md            < 500 lines of body; the procedure
├── scripts/            runnable, --help, side effects obvious from the name
├── references/         long material, read only when the body points there
└── assets/             templates and files used as-is, not read into context
```

- **Body under 500 lines.** Progressive disclosure is the whole design: the
  agent reads SKILL.md, then opens a `references/*.md` only if the current branch
  needs it. Tables of flags, schemas, and edge cases belong in references.
- **A reference nobody links to is a reference nobody reads.** Link each one with
  a sentence saying *when* to open it.
- **`assets/` is for output material** (a template README, a fixture image), not
  documentation.
- Paths are POSIX with forward slashes, always — skills get read on Windows too.

## Writing the body

1. **Open with the rules that outrank the workflow.** Two prohibitions that
   prevent the most common failure modes, because a skill that only contains
   steps teaches the sequence and not the judgement.
2. **Number the workflow.** An agent follows `### 1. Audit` more reliably than
   prose that implies order.
3. **Explain why each step exists.** "Audit before writing, because writing first
   commits you to fixing the wrong thing" survives contact with a repo that
   differs from yours; a bare command does not.
4. **Every command must run verbatim from the skill directory**, and every script
   must answer `--help`. `validate_skills.py --strict` executes each script with
   `--help` in a temp directory to prove it.
5. **Document failure modes in a table.** Symptom / cause / what to do. This is
   the highest-value content in an instructional file: it is where the author's
   experience actually transfers.
6. **Scripts beat prose** for anything exact (dimension parsing, byte budgets,
   palette generation). Prose beats scripts for anything judgemental.
7. Do not write "You should now have a GIF." Assert nothing the agent cannot
   check. Give it the check.

## Scripts

- Shebang, mode `755`, and a real `--help` that exits 0 anywhere in the argument
  list, before arity is enforced — an agent must be able to introspect without
  guessing positional arguments.
- **Distinct exit codes carrying distinct meanings** (`3` dependency missing,
  `4` goal unreachable, `2` usage) so the caller branches instead of parsing text.
- Degrade loudly: when ffmpeg is missing, exit 3 with the install command. Do not
  emit a partial file.
- Dependencies resolve from the *target* project, not globally.
- Never assume a Python image library. `skills/repo-demo-capture/scripts/_media_common.py`
  reads PNG/GIF/JPEG/WEBP dimensions and GIF frame counts from headers so
  verification runs in a bare CI container.

## Test the skill, not just the files

The validator proves the shape. Shape is not quality:

```bash
python3 scripts/validate_skills.py --strict      # frontmatter, links, --help smoke test
python3 scripts/new_skill.py try-me --scripts    # scaffold to compare against
```

Then use it. Run the skill against a repo you did not write (RackMap serves as the
fixture here) and check that a step you thought was obvious survives a codebase
with different conventions. Fix the skill, not the run.

## Adding a skill

```bash
python3 scripts/new_skill.py my-skill --dir . --scripts --references
# edit SKILL.md: description first, then rules, then workflow
python3 scripts/validate_skills.py --strict --only my-skill
```

Name it after the *verb*, not the topic: `repo-demo-capture` (does something),
not `demo` (a subject). Then update the table in `README.md` and add one line to
`docs/publishing.md` if the install path changes.

## Pull requests

Install the hooks you care about and let CI be the arbiter:

```bash
python3 scripts/validate_skills.py --strict            # or: node bin/cli.mjs validate --strict
python3 skills/repo-launch-kit/scripts/check_readme.py README.md docs/*.md
node bin/cli.mjs index                                  # SKILL_INDEX.yml still matches skills/?
```

If you changed `install.sh` or skill *discovery*, also validate an install target,
not just this checkout — symlinks and copies behave differently from a repo:

```bash
target=$(mktemp -d)
bash install.sh -a "$target"                      # default: symlinks
python3 scripts/validate_skills.py "$target" --strict
bash install.sh -a "$target" --copy --force       # standalone copies
python3 scripts/validate_skills.py "$target" --strict
```

All three run in CI on every push and pull request; a failing one is a merge
blocker, not advice. `node bin/cli.mjs index --write` regenerates
`SKILL_INDEX.yml` from the frontmatter - never hand-edit that file.

Keep `SKILL.md` changes and `scripts/` changes in separate commits when they are
unrelated: a body rewrite that also changes a flag makes the diff unreadable, and
the flag is what breaks people.

## Shipping it

`skills/<name>/` is discovered automatically, so a new skill needs no registry
edit. `SKILL_INDEX.yml` is generated metadata and `package.json` versions the
whole bundle together. The tarball, npm scope, provenance and CI-publish
decisions are in [publishing.md](publishing.md).
