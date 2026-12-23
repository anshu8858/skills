# Publishing and installing this repo

Two audiences, one document:

- **You want these skills in a project or on your machine** -> [Install](#install-a-skill).
- **You want to publish your own skills repo** -> [Publish](#publish-your-own-repo).

Every command below was run or copied from primary docs (npm, pnpm, Bun, the
`skills` CLI, GitHub Copilot, agentskills.io). Where a claim could not be
verified it says so, because a plausible-looking install command that fails is
worse than no command.

---

## Install a skill

### 1. skills CLI - no package to install

[`skills`](https://www.npmjs.com/package/skills) (`vercel-labs/skills`) is the
closest thing the ecosystem has to a package manager. It reads sources from
GitHub, git URLs, local directories and `/.well-known/skills` endpoints.

```bash
# both skills from this repo, into ./<agent>/skills of the current project
npx skills add anshu8858/skills

# one skill only
npx skills add anshu8858/skills@repo-launch-kit

# user-level instead of project-level, and skip the confirmation prompt
npx skills add anshu8858/skills@repo-demo-capture -g -y

# pick the agent directory explicitly (claude-code, codex, cursor, opencode, ...)
npx skills add anshu8858/skills -a codex

# offline / no-symlink environments
npx skills add ./skills/repo-launch-kit --copy
```

`npx` ships with npm, so the first line works on any machine with Node. Add
`--check` to see whether installed skills are out of date, and
`npx skills update` to pull new versions.

### 2. npm / pnpm / Bun as a dev dependency

> **Not published yet.** `@anshu8858/skills` is packaged and the tarball is
> verified locally, but the registry does not have it, so nothing below works
> until the first `npm publish` (or the CI publish below). The git-based
> channels above are the ones that work today. Everything in the rest of this
> section is the mechanism, verified from npm's own docs and `npm pack`.

Because the skills live under `skills/<name>/SKILL.md`, they follow the
[skills-npm](https://github.com/antfu/skills-npm) layout convention and are
discovered without any configuration file:

```bash
npm  install -D @anshu8858/skills && npx  skills sync
pnpm add       -D @anshu8858/skills && pnpm exec skills sync
bun   add      -D @anshu8858/skills && bunx           skills sync
```

`skills sync` scans `dependencies`, `devDependencies`, `optionalDependencies`
and `peerDependencies` in every `package.json`, looks for `SKILL.md`,
`skills/<name>/SKILL.md` and `dist/skills/<name>/SKILL.md` inside them, and
links each one into `.agents/skills/` plus the agent directories you use. That
means the skills update when the package updates - one upgrade instead of a
re-clone.

To make it automatic on install, add the hook to the **consuming** project:

```json
{ "scripts": { "prepare": "skills sync -y" } }
```

Without the `skills` CLI at all, the files are just files -
`node_modules/@anshu8858/skills/skills/repo-launch-kit/` is readable by any
agent that can be pointed at a directory.

### 3. This repo's own CLI

Useful when you want an install without the `skills` CLI's telemetry, lock file
or symlink behaviour, or when you are targeting a directory it does not know:

```bash
npx @anshu8858/skills list                       # what ships in the package
npx @anshu8858/skills add repo-launch-kit        # -> .github/skills (git repo) or ~/.agents/skills
npx @anshu8858/skills add -g --agent claude      # -> ~/.claude/skills
npx @anshu8858/skills add --agent /some/path     # any directory
npx @anshu8858/skills validate --strict
npx @anshu8858/skills audit . --offline          # launch-readiness score for a repo
npx @anshu8858/skills check-readme README.md     # broken links, badge endpoints, alt text
```

`add` never overwrites an existing skill: it reports the skip and exits 1 so a
script notices. `--force` replaces.

### 4. curl, one line

```bash
curl -fsSL https://raw.githubusercontent.com/anshu8858/skills/main/install.sh | bash
```

The installer self-clones into a temp directory, then symlinks each skill into
an agent directory (default `.github/skills` inside a git repo, else
`~/.agents/skills`). Flags survive the pipe:
`| bash -s -- --agent claude -s repo-demo-capture`. Use `--copy` where
symlinks are unwelcome and `--force` to replace. If you would rather not pipe a
remote script into a shell, read it first - `curl -fsSL <url> | less`.

### 5. git clone, no tooling

Spec-conformant and dependency-free; the Agent Skills spec defines a directory
format, not a registry.

```bash
git clone https://github.com/anshu8858/skills.git ~/src/anshu-skills
mkdir -p ~/.agents/skills
ln -s ~/src/anshu-skills/skills/repo-launch-kit ~/.agents/skills/repo-launch-kit
ln -s ~/src/anshu-skills/skills/repo-demo-capture ~/.agents/skills/repo-demo-capture
```

`git pull` in that clone is now the update mechanism.
`npx skills migrate` exists to move hand-placed directories into
`.agents/skills/` if you prefer the standard location later.

### Where skills are loaded from

Verified from GitHub Copilot's docs and the `skills` CLI's agent definitions:

| Location                          | Scope   | Read by                                                    |
| --------------------------------- | ------- | ---------------------------------------------------------- |
| `.github/skills/<name>/SKILL.md`  | project | VS Code Copilot (also reads `.claude/skills`, `.agents/skills`) |
| `.agents/skills/<name>/SKILL.md`  | project | universal: Codex, Cursor, Windsurf, Gemini CLI, opencode    |
| `~/.agents/skills/<name>/`        | user    | the same open group of agents                              |
| `~/.copilot/skills/<name>/`       | user    | GitHub Copilot                                             |
| `~/.claude/skills/<name>/`        | user    | Claude Code (`$CLAUDE_CONFIG_DIR` overrides)               |
| `.claude/skills/<name>/`          | project | Claude Code, Copilot                                       |

Commit the project-level ones; keep personal preferences in the user-level
ones. Reload the agent after installing (VS Code: **Developer: Reload Window**)
- the directory is scanned at start-up, not on change.

Two honest caveats:

- Cursor's own skill docs could not be verified: the URL currently redirects to
  an unrelated product's documentation. The `.agents/skills` mapping for Cursor
  comes from the `skills` CLI's source, not from Cursor.
- skills.sh has no submission or crawl API. A repo appears in its leaderboard
  because people ran `npx skills add owner/repo` - anonymous telemetry, not a
  directory listing. `DISABLE_TELEMETRY=1` opts out.

---

## Publish your own repo

### Decide the shape first

| Shape                       | Do it when                                                                       |
| --------------------------- | -------------------------------------------------------------------------------- |
| One umbrella package        | skills share scripts/templates, version together, install is "one line" (this repo) |
| npm workspaces, 1 per skill | skills have different owners, licences, or release cadences                      |
| No package at all           | git + the `skills` CLI is enough; nothing to install into `node_modules`          |

Umbrella is the right default for a personal skills repo: one version, one
`npm pack --dry-run` to verify, one install command. Per-skill packages buy
independent dist-tags and independent trusted publishers - overkill below about
ten skills with different owners. (This row is judgement, not a documented
tradeoff.)

### 1. Layout

```text
package.json
bin/cli.mjs                 # optional zero-dependency installer
skills/
  repo-launch-kit/
    SKILL.md
    scripts/  references/  assets/
  repo-demo-capture/
    SKILL.md
    scripts/  references/  assets/
```

`skills/<name>/` is what both the `skills-npm` convention and
`skills sync` auto-discover, so no manifest field is needed. Do **not** put
paths in the package.json `skills` field - that field exists to declare
*external* sources (`owner/repo@skill`, `npm:other-pkg`), and local paths in it
are invalid.

### 2. package.json

The parts that matter, with the reason attached:

```json
{
  "name": "@anshu8858/skills",
  "version": "0.1.0",
  "type": "module",
  "license": "MIT",
  "bin": { "anshu-skills": "bin/cli.mjs" },
  "files": [
    "skills",
    "bin/cli.mjs",
    "scripts",
    "docs",
    "SKILL_INDEX.yml",
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE"
  ],
  "engines": { "node": ">=18" },
  "publishConfig": { "access": "public", "provenance": true },
  "scripts": { "prepublishOnly": "python3 scripts/validate_skills.py --strict" }
}
```

- **`files`** is a tarball allowlist. Prefer it to a root `.npmignore`, which
  is a denylist you will forget to update; note `bin` entries and
  `package.json`/`README`/`LICENSE` are packed regardless.
- **No `exports` field.** `exports` locks the package to the entry points it
  lists, and consumer tooling here wants to read files by path.
- **No `main`/`types`** unless you actually ship importable JavaScript.
- **`publishConfig.access: public`** is mandatory for a scoped package:
  `npm publish` on a scope defaults to private and fails on the free plan.
- **`publishConfig.provenance: true`** is one of the documented ways to force
  provenance instead of remembering the `--provenance` flag.
- **`prepublishOnly`** is the gate. Whatever runs here is the difference
  between "the published tarball is valid" and "someone found out first".

### 3. Verify the tarball before publishing

```bash
npm pack --dry-run                      # file list + size
npm pack --dry-run --json | head -40    # same, machine-readable
npm pack                                # actually build the .tgz
tar -tzf anshu8858-skills-0.1.0.tgz | head
```

Read the file list. The most common publish mistakes are a missing `skills/`
directory (typo in `files`), a `tests/` or `.venv/` directory that shipped by
accident, and executable bits lost on `scripts/*.sh` - the CLI and installer
both break silently if a script is not executable, so keep the git mode bits
right (`git update-index --chmod=+x path`) and check `tar -tvzf` shows
`rwxr-xr-x`.

Also grep the tarball for `TODO`, `your-name`, `your-github-username` - your
own template placeholders that never got filled in. `install_templates.py`
deliberately exits non-zero while placeholders remain; do not publish a package
whose templates still contain them.

### 4. Publish

```bash
npm login                               # or: npm adduser
npm publish --access public --provenance
```

`--provenance` only works when npm can attest to the build environment: either
your account is logged in with a passkey (TOTP-only 2FA accounts cannot do OIDC
publishing without the OSSF security-admins exemption) or you publish from
GitHub Actions with `id-token: write`. Otherwise drop the flag and publish with
a token, then add provenance to the next version.

Published versions are immutable: **a published version number can never be
reused**, even after `npm unpublish`. If you published a broken 0.1.0, publish
0.1.1 and deprecate the old one:

```bash
npm deprecate @anshu8858/skills@0.1.0 "broken: skills/ missing from tarball"
npm dist-tag add @anshu8858/skills@0.1.1 latest
```

Use `npm version patch|minor|major` (it bumps, commits and tags in one step) and
`npm publish --tag next` for anything you do not want on `latest`.

### 5. Publish from CI instead of your laptop

npm's documented GitHub Actions flow - no long-lived token with trusted
publishing:

```yaml
name: Publish
on:
  release:
    types: [published]
jobs:
  npm:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write # required for provenance / OIDC
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22.x"
          registry-url: "https://registry.npmjs.org"
          package-manager-cache: false
      - run: npm ci
      - run: npm publish --provenance --access public
        env:
          NODE_AUTH_TOKEN: ${{ secrets.NPM_TOKEN }}
```

Notes that save an afternoon:

- Trusted publishers are bound to a **workflow file path** (or an environment).
  Pick a file you will never reuse for anything else, because renaming or
  repurposing it breaks publishing.
- The trusted publisher only exists **after** the first publish made through
  it; a first publish with a token does not create it.
- Provenance and trusted publishing work **only with the npm registry** - not
  with a private mirror.
- Consumers check it with `npm audit signatures`, which verifies the provenance
  attestations of what was downloaded (use a recent npm for this).
- Keep the validate job and the publish job separate: the validator needs
  Python and ffmpeg, publishing needs neither, and you do not want a CI
  optimisation to remove the gate.

### 6. Other registries

- **pnpm**: `pnpm publish` attaches provenance itself for public packages from
  public repos; dist-tags need *Allow npm dist-tag* plus `id-token: write` and
  go through `pnpm dist-tag add|ls|rm`. pnpm alone supports
  `publishConfig.directory` if you generate the publishable tree into `dist/`;
  npm has no equivalent.
- **Bun**: `bun publish` works for a plain publish; its docs cover neither
  provenance nor trusted publishing, so do not claim CI provenance for a
  Bun-published package.
- **jsDelivr / unpkg**: any published tarball is instantly readable at
  `https://cdn.jsdelivr.net/npm/@anshu8858/skills@latest/skills/repo-launch-kit/SKILL.md`,
  which is a nice way to let people read a skill before installing it.
- **GitHub Releases**: attach the `npm pack` tarball if you want a permanent
  download link per release; release assets allow far more than a git blob and
  keep the download out of your repo's git history.
- **Your own registry endpoint**: the skills CLI discovers
  `/.well-known/agent-skills/index.json` (or `/.well-known/skills/`) on any
  domain, schema `https://schemas.agentskills.io/discovery/0.2.0/schema.json`.
  That is how you host skills on an intranet with no npm.

---

## What must be true before any of this

1. `node bin/cli.mjs validate --strict` exits 0 (aka `npm run validate`).
2. `node bin/cli.mjs index --write` left `SKILL_INDEX.yml` unchanged - do not
   hand-edit that file; regenerate it, and the CI job runs `index` in check
   mode.
3. `npm run lint:docs` and `python3 docs/assets/make_hero.py --check` pass, so
   the README and its diagram match the repo they describe.
4. `npm pack --dry-run` shows `skills/`, `bin/`, `docs/` and nothing that
   should stay private.
5. The two skills were used on a real repository since the last version bump,
   and `CHANGELOG.md` has an entry for the version being published.
   A skill that has only ever been validated is a file that has never been
   tested.
