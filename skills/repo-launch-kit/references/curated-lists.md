# Curated lists: getting listed without getting banned

Verified against the sources themselves (2026-02). Rules change; re-read the
target list's `CONTRIBUTING.md` before drafting, and note *which* repo you read —
for awesome-selfhosted the real rules live in
`awesome-selfhosted/awesome-selfhosted-data/CONTRIBUTING.md`, because the list
repo is generated and has no contributing guide of its own.

## The rule that changes how an agent may help

**awesome-selfhosted refuses LLM/AI-generated contributions.** Their
`CONTRIBUTING.md` states that contributions created or drafted with LLM or
automated assistance are refused, and instructs agents not to write or submit
entries, not to check the human-attestation box, and not to comment or reply in
the project's own voice. `sindresorhus/awesome` rejects AI-generated PRs too.

Therefore, for this list (and treat any list with a similar clause the same way):

- An agent may **verify facts, format the line, and draft the PR text**.
- A **human** reads it, takes responsibility for it, pastes it, and submits it.
- An agent must **not** open the PR, must **not** tick an attestation checkbox,
  and must **not** reply to maintainer comments.
- The PR must state the relationship. Self-promotion is allowed *only* in a
  dedicated PR that says whose project it is; creating an account to dodge that is
  explicitly refused.

Practical consequence: this skill's job ends at
`docs/awesome-selfhosted-entry.md` + a draft PR body, printed for you to review.

## awesome-selfhosted entry format

Single line, in the right section, alphabetically. Exact shape:

```markdown
- [RackMap](https://github.com/owner/rackmap)![quality badge](https://img.shields.io/... "Clicks to visit; verified in the data on GitHub-stars and changesets-date") - One sentence, max 250 characters. ![Language icons](...)![license icon](https://awesome-selfhosted.net/license.svg "License icon")
```

Hard requirements from the contributing guide:

- description ≤**250 characters**, no marketing voice, no "amazing/simple/robust"
- HTTPS URLs only; no link shorteners; no tracking parameters
- alphabetised inside the section; no blank lines; no nested lists
- one section/category per entry; the entry must land in the right one
- the licence in the icon must match the actual `LICENSE` file
- **"not for another project"**: the software must be usable without some other
  service. An agent/plugin that requires a specific host product does not qualify
- no Cloud-proprietary dependency
- no unfilled placeholders — a real 2026 PR was declined for a literal
  `URL_NAME_HERE`

The list's linter (hecat) rejects lines >1023 characters and empty sections; it
tolerates up to 21 consecutive entries out of alphabetical order, which is a
mercy, not a licence.

Before submitting, self-check the repo: is there a licence file, a README a
stranger can follow, a git history with more than one commit, an actually running
URL, and does someone answer issues? Lists reject abandoned-looking repos
regardless of how good the entry line is.

## Other lists, with their own rules to read first

| List | What it actually requires (verify before use) |
|---|---|
| `sindresorhus/awesome` | awesome-lint passes on the *list*, and AI-generated PRs refused; projects should be genuinely awesome, not merely existing |
| `awesome-selfhosted` | as above; entries live in the `-data` repo |
| `PikaPack` / `Awesome-Selfhosted-Docker`-style mirrors | usually ingest from awesome-selfhosted; a PR there is redundant |
| Homebrew/homebrew-core | formula + CI + a real tagged release + maintainable by a stranger; expect a review backlog |
| LinuxServer.io / truecharts /社区 charts | their templates are curated; you must be able to maintain the chart |
| Product Hunt | a launch is a *day*, not a listing: schedule it, be present in comments all day |
| alternativeto / SaaSHub / OSS directories | low effort, low value; do these last, never first |

## Pre-flight (run it, do not eyeball it)

```bash
python3 scripts/audit_repo.py . --min-score 85 --fail-warnings
python3 ../repo-demo-capture/scripts/verify_media.py . --readme README.md --strict
# the entry line, measured not estimated:
python3 - <<'PY'
line = open('docs/awesome-selfhosted-entry.md').read().strip().splitlines()[-1]
print(len(line), len(line) <= 1023)
import re
m = re.search(r'- \[[^\]]+\]\(([^)]+)\).*?- (.*?)(?: !\[|$)', line)
print("url:", m.group(1) if m else None)
print("desc chars:", len(m.group(2).strip()) if m else None, "(limit 250)")
PY
```

Then: open the target repo, read its `CONTRIBUTING.md` **today**, submit one PR
for one entry, and stay available in the thread for a week. Two weeks later, if
merged, add the "awesome" badge — never before.
