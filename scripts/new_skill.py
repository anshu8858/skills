#!/usr/bin/env python3
"""Scaffold a new skill directory that passes the validator on day one.

  new_skill.py NAME [--title "Human title"] [--description "..."] [--dir DIR]
                   [--scripts] [--references] [--assets] [--list]

NAME must match the directory it creates: lowercase letters, digits and single
hyphens, 1-64 characters. That is not a style rule — the Agent Skills spec
requires `name` to equal the directory name, and a mismatch is the single most
common reason a skill silently fails to load.

Exit codes: 0 created/ok · 1 refused (exists/invalid) · 2 bad usage
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

# Deliberately only the six keys the spec allows. Adding a pet key ("author",
# "version", "license") is the fastest way to make a skill rejected by a strict
# host; put that information in the SKILL.md body or metadata instead.
LEGAL_KEYS = ("name", "description", "compatibility", "allowed-tools", "license", "metadata")

SKILL_TEMPLATE = '''---
name: {name}
description: >-
  {description}
compatibility: {compatibility}
metadata:
  category: {category}
  triggers: {triggers}
---

# {title}

One paragraph that says what this skill produces and what "done" means. A skill
is a procedure, not an essay: the agent already knows the domain, it does not
know *your* sequence of steps, your gotchas, or your definition of finished.

## Rules that outrank the workflow

- The one rule that prevents the most common failure, stated as a prohibition.
- The one rule that keeps output honest (verify, or say you did not).

## Workflow

### 1. First step
{first_step}
Explain *why* this step exists, not just what to type. Steps that can fail should
say what the failure looks like and what to do about it.

### 2. Second step

## Failure modes

| Symptom | Cause | Do this |
|---|---|---|
| TODO | TODO | TODO |
{reference_section}'''

# Both blocks below are inserted only when the matching flag actually creates the
# file. A scaffold that links a script or reference it did not write fails
# validation, which is the first thing a new user does.
FIRST_STEP_TMPL = '''
```bash
python3 scripts/%s.py --help
```
'''

# Only appended when --references actually creates the file: a SKILL.md that
# links a reference which does not exist fails validation.
REFERENCE_SECTION = '''
## Reference files

- [references/details.md](references/details.md) — the long material, loaded only
  when needed. Keep SKILL.md under 500 lines by pushing tables, schemas and
  edge cases here.
'''

SCRIPT_TEMPLATE = '''#!/usr/bin/env python3
"""One-sentence purpose.

  {name}.py [ARGS] [--json]

Say what a *successful* run looks like, then the exit codes:
0 ok · 1 work incomplete · 2 usage error · 3 missing dependency
"""

from __future__ import annotations

import argparse
import json
import sys


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="{name}.py", description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    result = {{"ok": True}}
    print(json.dumps(result, indent=2) if args.json else "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

REFERENCE_TEMPLATE = '''# {title}: details

Move material here when SKILL.md would exceed 500 lines, when it is needed only
in a branch of the workflow, or when it is a reference table rather than a
procedure. Link it from SKILL.md with one sentence saying *when* to open it —
otherwise the agent never does.

Keep the same rule as SKILL.md: every claim verifiable, every command copy-paste
correct.
'''


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="new_skill.py", description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="?")
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="TODO: what it does AND when to use it. "
                                             "The model reads only name+description before "
                                             "deciding whether to load this skill, so the "
                                             "trigger belongs here, not in the body.")
    ap.add_argument("--compatibility", default="python3 3.9+; no network required.")
    ap.add_argument("--category", default="documentation")
    ap.add_argument("--triggers", default="TODO, comma, separated, keywords")
    ap.add_argument("--dir", default=".", help="repository root to create the skill in")
    ap.add_argument("--scripts", action="store_true")
    ap.add_argument("--references", action="store_true")
    ap.add_argument("--assets", action="store_true")
    ap.add_argument("--list", action="store_true", help="list skills and exit")
    args = ap.parse_args(argv)

    root = Path(args.dir).resolve()
    if args.list:
        for md in sorted(root.glob("*/SKILL.md")):
            print(md.parent.name)
        return 0
    if not args.name:
        ap.error("NAME is required (or use --list)")

    name = args.name
    if not NAME_RE.fullmatch(name):
        print(f"error: {name!r} is not a valid skill name.\n"
              "  lowercase a-z, digits, single hyphens, must start with a letter or\n"
              "  digit, at most 64 characters. No underscores, no leading hyphen.", file=sys.stderr)
        return 1

    skill = root / name
    if (skill / "SKILL.md").exists():
        print(f"error: {skill} already has a SKILL.md — edit it instead of regenerating", file=sys.stderr)
        return 1
    if skill.exists() and any(skill.iterdir()):
        print(f"error: {skill} exists and is not empty; refusing to merge", file=sys.stderr)
        return 1

    title = args.title or name.replace("-", " ").title()
    skill.mkdir(parents=True, exist_ok=True)
    (skill / "SKILL.md").write_text(
        SKILL_TEMPLATE.format(name=name, title=title, description=args.description,
                             compatibility=args.compatibility[:500], category=args.category,
                             triggers=args.triggers,
                             first_step=FIRST_STEP_TMPL % name if args.scripts else "",
                             reference_section=REFERENCE_SECTION if args.references else ""),
        encoding="utf-8")
    created = ["SKILL.md"]

    if args.scripts:
        (skill / "scripts").mkdir(exist_ok=True)
        script = skill / "scripts" / f"{name}.py"
        script.write_text(SCRIPT_TEMPLATE.format(name=name), encoding="utf-8")
        script.chmod(0o755)
        created.append(f"scripts/{name}.py")
    if args.references:
        (skill / "references").mkdir(exist_ok=True)
        (skill / "references" / "details.md").write_text(
            REFERENCE_TEMPLATE.format(title=title), encoding="utf-8")
        created.append("references/details.md")
    if args.assets:
        (skill / "assets").mkdir(exist_ok=True)
        created.append("assets/")

    print(f"created {name}/" + "\n  ".join([""] + created))
    print("\nnext: edit the description first (it is the only thing the model sees "
          "before loading), then run\n  python3 scripts/validate_skills.py --strict --only " + name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
