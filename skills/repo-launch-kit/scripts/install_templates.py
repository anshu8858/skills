#!/usr/bin/env python3
"""Copy community-file templates into a repo, never over a real file.

  install_templates.py [REPO] [--list] [--only GROUP[,GROUP]] [--dest-dir DIR]
                       [--force] [--json] [--dry-run] [--from DIR]

Groups: funding, security, support, contributing, coc, issue-forms, pr.
Templates live in ../assets/templates/.github/ next to this script. Existing
files are skipped and reported, because a real SECURITY.md naming a PGP key
outranks any template; --force still refuses silently-changed files, it just
writes a `.new` next to the original for you to merge.

Exit codes: 0 all requested files present/written · 1 nothing written/merge needed · 2 bad usage
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent / "assets" / "templates" / ".github"

GROUPS: dict[str, list[str]] = {
    "funding": ["FUNDING.yml"],
    "security": ["SECURITY.md"],
    "support": ["SUPPORT.md"],
    "contributing": ["CONTRIBUTING.md"],
    "coc": ["CODE_OF_CONDUCT.md"],
    "pr": ["PULL_REQUEST_TEMPLATE.md"],
    "issue-forms": ["ISSUE_TEMPLATE/config.yml", "ISSUE_TEMPLATE/bug.yml",
                    "ISSUE_TEMPLATE/feature.yml", "ISSUE_TEMPLATE/question.yml"],
}

# Files that belong at the repo root rather than under .github/
ROOT_LEVEL = {"CONTRIBUTING.md", "CODE_OF_CONDUCT.md"}

# Text that must be replaced before a template is committed. A template shipped
# with placeholders is only useful if leaving them behind is impossible to miss.
PLACEHOLDERS = ("your-org", "your-user", "your-project", "your-repo", "you@example.com",
                "security@example.com", "owner/repo", "TODO:", "ALTERNATE-CONTACT",
                "URL_NAME_HERE")


def plan(repo: Path, groups: list[str]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    missing: list[str] = []
    for g in groups:
        for rel in GROUPS[g]:
            src = TEMPLATE_ROOT / rel
            if not src.is_file():
                missing.append(rel)
                continue
            files.append(src)
    return files, missing


def dest_for(repo: Path, src: Path) -> Path:
    rel = src.relative_to(TEMPLATE_ROOT)
    if rel.name in ROOT_LEVEL:
        return repo / rel.name
    return repo / ".github" / rel


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="install_templates.py",
                                 description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--list", action="store_true", help="show groups and their files, then exit")
    ap.add_argument("--only", default="", help="comma-separated groups")
    ap.add_argument("--from", dest="from_dir", help="use templates from another directory")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="write conflicted files as <name>.new instead of only reporting")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    global TEMPLATE_ROOT
    if args.from_dir:
        TEMPLATE_ROOT = Path(args.from_dir).resolve()

    groups = [g.strip() for g in args.only.split(",") if g.strip()] or list(GROUPS)
    unknown = [g for g in groups if g not in GROUPS]
    if unknown:
        print(f"error: unknown group(s): {', '.join(unknown)}\n"
              f"available: {', '.join(GROUPS)}", file=sys.stderr)
        return 2

    if args.list:
        for g in groups:
            print(f"{g}:")
            for rel in GROUPS[g]:
                mark = "·" if (TEMPLATE_ROOT / rel).is_file() else "MISSING"
                print(f"  {mark} {rel}")
        return 0

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: {repo} is not a directory", file=sys.stderr)
        return 2
    if not TEMPLATE_ROOT.is_dir():
        print(f"error: template directory not found: {TEMPLATE_ROOT}", file=sys.stderr)
        return 2

    wanted, missing = plan(repo, groups)
    if missing:
        print(f"error: templates missing from distribution: {', '.join(missing)}", file=sys.stderr)
        return 2
    src_of = {dest_for(repo, src): src for src in wanted}

    written, skipped, conflicts = [], [], []
    for dest, src in src_of.items():
        if dest.exists():
            (conflicts if args.force else skipped).append(dest)
            continue
        if args.dry_run:
            written.append(dest)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        written.append(dest)

    # --force never clobbers: it writes <name>.new so the operator merges by hand.
    resolved: list[Path] = []
    for dest in conflicts:
        alt = dest.with_name(dest.name + ".new")
        if not args.dry_run:
            alt.write_text(src_of[dest].read_text(encoding="utf-8"), encoding="utf-8")
        resolved.append(alt)
    conflicts = resolved

    placeholders = sorted({
        ph for dest in written if not args.dry_run and dest.is_file()
        for ph in PLACEHOLDERS
        if ph in dest.read_text(encoding="utf-8", errors="replace")
    })

    if args.json:
        print(json.dumps({"repo": str(repo), "groups": groups, "dry_run": args.dry_run,
                          "written": [str(p) for p in written],
                          "skipped_existing": [str(p) for p in skipped],
                          "conflicts_written_as_new": [str(p) for p in conflicts],
                          "placeholders_to_fill": placeholders,
                          "ok": not placeholders}, indent=2))
    else:
        verb = "would write" if args.dry_run else "wrote"
        print(f"\n  {verb} {len(written)} file(s) from {', '.join(groups)}")
        for p in written:
            print(f"    + {p.relative_to(repo)}")
        if skipped:
            print(f"  kept {len(skipped)} existing file(s) — yours win, always:")
            for p in skipped:
                print(f"    = {p.relative_to(repo)}")
        if conflicts:
            print(f"  {len(conflicts)} existing file(s) copied aside for merging:")
            for p in conflicts:
                print(f"    → {p.relative_to(repo)}")
        if placeholders:
            print("\n  fill these placeholders before committing, then commit:")
            for ph in placeholders:
                print(f"    {ph}")
            if not args.dry_run:
                flags = " ".join(f"-e {ph!r}" for ph in placeholders)
                print(f"\n  grep for them:\n    grep -rn {flags} .github CONTRIBUTING.md CODE_OF_CONDUCT.md")
        print()

    if args.dry_run:
        return 0
    return 1 if placeholders else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
