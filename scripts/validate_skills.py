#!/usr/bin/env python3
"""Validate Agent Skills in this repository against the Agent Skills spec.

Checks are the ones that silently break skills in clients: name/directory
disagreement, a description too short or too long to be loaded, unknown
frontmatter keys, referenced files that do not exist, missing executable bits,
and scripts whose --help explodes.

Usage:
    validate_skills.py [ROOT] [--json] [--fix] [--no-smoke] [--strict]

Exit codes:
    0  all skills valid
    1  at least one hard error
    2  bad usage / no skills found
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME = 64
MIN_DESC = 20
MAX_DESC = 1024
SOFT_WARN_DESC = 500
MAX_SKILL_LINES = 500
MAX_COMPAT = 500
EXCLUDE_DIRS = {"node_modules", ".git", "dist", "build", "site-packages", "__pycache__"}


class Issue:
    def __init__(self, skill: str, path: str, level: str, code: str, message: str, fixable: bool = False):
        self.skill = skill
        self.path = path
        self.level = level  # error | warning
        self.code = code
        self.message = message
        self.fixable = fixable

    def as_dict(self) -> dict:
        return {
            "skill": self.skill,
            "path": self.path,
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "fixable": self.fixable,
        }


class Finding:
    """Result of parsing one SKILL.md."""

    def __init__(self, skill_dir: Path, md: Path):
        self.skill_dir = skill_dir
        self.md = md
        self.frontmatter: dict[str, str] = {}
        self.body: str = ""
        self.parsed = False


def split_frontmatter(text: str) -> tuple[str | None, str, list[str]]:
    """Return (frontmatter_block, body, notes). Frontmatter must be first."""
    notes: list[str] = []
    if text.startswith("\ufeff"):
        notes.append("file starts with a UTF-8 BOM; strip it")
        text = text[1:]
    if not text.startswith("---"):
        return None, text, notes + ["missing YAML frontmatter block"]
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return None, text, notes + ["frontmatter must start on line 1"]
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            block = "\n".join(lines[1:idx])
            body = "\n".join(lines[idx + 1 :])
            return block, body, notes
    return None, text, notes + ["frontmatter block is never closed"]


def parse_simple_yaml(block: str) -> tuple[dict[str, str], list[str]]:
    """Parse the flat mapping with folded/literal blocks that SKILL.md needs.

    Deliberately not a YAML dependency: the spec only needs scalars here, and a
    validator that itself crashes on odd quoting is worse than no validator.
    """
    out: dict[str, str] = {}
    notes: list[str] = []
    key_re = re.compile(r"^([A-Za-z0-9_.-]+):(.*)$")
    current: str | None = None
    buf: list[str] = []
    folded = False

    def flush() -> None:
        nonlocal current, buf
        if current is None:
            return
        if folded:
            out[current] = re.sub(r"\s+", " ", " ".join(buf)).strip()
        else:
            out[current] = "\n".join(buf).strip()
        current = None
        buf = []

    for raw in block.split("\n"):
        if not raw.strip():
            if current is not None:
                buf.append("")
            continue
        match = key_re.match(raw)
        if match and not raw.startswith((" ", "\t")):
            flush()
            key, rest = match.group(1), match.group(2).strip()
            current = key
            folded = rest.startswith(">") or rest.startswith("|")
            if folded:
                rest = ""
            if rest:
                buf = [rest.strip().strip('"').strip("'")]
                flush()
            continue
        if current is None:
            notes.append(f"line outside any key, ignored: {raw[:60]!r}")
            continue
        buf.append(raw.strip())
    flush()
    return out, notes


def find_skills(root: Path) -> list[Path]:
    """Skill directories are anywhere a SKILL.md lives, excluding node_modules.

    Uses os.walk(followlinks=True) rather than Path.rglob because the common
    install shape is a *symlinked* skill directory (install.sh and
    `npx skills add` both symlink by default), and rglob does not descend into
    symlinked directories: validating an install target would report
    "no skill named X" for skills that are plainly there.
    """
    found: list[Path] = []
    seen: set[str] = set()

    def walk(directory: Path) -> None:
        real = directory.resolve()
        key = str(real)
        if key in seen:  # a symlink loop must not hang the validator
            return
        seen.add(key)
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
        except (PermissionError, OSError):
            return
        for entry in entries:
            if entry.is_dir():
                if entry.is_symlink():
                    if entry.name not in EXCLUDE_DIRS:
                        walk(entry)
                    continue
                if entry.name in EXCLUDE_DIRS:
                    continue
                walk(entry)
            elif entry.is_file() and entry.name == "SKILL.md":
                found.append(entry)

    if (root / "SKILL.md").is_file():
        found.append(root / "SKILL.md")
    walk(root)
    return sorted(set(found))


def check(frontmatter: dict[str, str], body: str, skill_dir: Path, root: Path) -> list[Issue]:
    issues: list[Issue] = []
    md = skill_dir / "SKILL.md"
    try:
        rel = str(md.relative_to(root))
    except ValueError:
        rel = md.name

    def err(code: str, msg: str, fixable: bool = False) -> None:
        issues.append(Issue(skill_dir.name, rel, "error", code, msg, fixable))

    def warn(code: str, msg: str) -> None:
        issues.append(Issue(skill_dir.name, rel, "warning", code, msg))

    if not frontmatter:
        err("frontmatter-missing", "SKILL.md has no parseable frontmatter block")
        return issues

    # name
    name = frontmatter.get("name", "")
    if not name:
        err("name-missing", "required frontmatter key `name` is absent", fixable=True)
    else:
        if len(name) > MAX_NAME:
            err("name-too-long", f"name is {len(name)} chars; the limit is {MAX_NAME}")
        if not NAME_RE.match(name):
            err(
                "name-format",
                "name must be lowercase a-z, digits and single hyphens, no leading/trailing hyphen "
                f"(got {name!r})",
            )
        if "--" in name:
            err("name-format", f"name contains a repeated hyphen: {name!r}")
        if name != skill_dir.name:
            err("name-dir-mismatch", f"name {name!r} does not match directory {skill_dir.name!r}", fixable=True)

    # description
    desc = frontmatter.get("description", "")
    if not desc:
        err("description-missing", "required frontmatter key `description` is absent", fixable=True)
    else:
        if len(desc) < MIN_DESC:
            err("description-too-short", f"description is {len(desc)} chars; minimum {MIN_DESC}")
        if len(desc) > MAX_DESC:
            err("description-too-long", f"description is {len(desc)} chars; the limit is {MAX_DESC}")
        if len(desc) > SOFT_WARN_DESC:
            warn(
                "description-verbose",
                f"description is {len(desc)} chars; descriptions are loaded into every session, "
                f"aim under {SOFT_WARN_DESC}",
            )
        if len(desc.split()) > 1 and re.match(r"^(this skill|this is|a skill)", desc, re.I):
            warn("description-self-referential", 'start the description with what it does / when to use it, not "This skill ..."')
        if "when to use" not in desc.lower() and "use when" not in desc.lower() and "use it when" not in desc.lower():
            warn(
                "description-no-trigger",
                "description states no trigger; include the situations that should activate it "
                "(what users say, which file types, which task)",
            )

    # optional keys
    compat = frontmatter.get("compatibility", "")
    if compat and len(compat) > MAX_COMPAT:
        err("compatibility-too-long", f"compatibility is {len(compat)} chars; the limit is {MAX_COMPAT}")
    allowed = {"name", "description", "license", "allowed-tools", "metadata", "compatibility", "version"}
    for key in frontmatter:
        if key not in allowed:
            warn("frontmatter-unknown-key", f"unknown frontmatter key {key!r}; spec allows {sorted(allowed)}")

    allowed_tools = frontmatter.get("allowed-tools", "")
    if allowed_tools and not re.match(r"^[A-Za-z0-9_*]+( [A-Za-z0-9_*]+)*$", allowed_tools):
        warn(
            "allowed-tools-format",
            "allowed-tools should be space-separated tool names, e.g. `Read Bash(git:*)`",
        )

    # size
    body_lines = len(body.split("\n"))
    if body_lines > MAX_SKILL_LINES:
        warn(
            "skill-md-long",
            f"body is {body_lines} lines; progressive disclosure favours moving detail to references/",
        )

    # referenced paths inside SKILL.md. Fenced blocks are excluded: a skill that
    # *teaches* markdown necessarily contains example links to files that are
    # supposed to exist in the reader's repo, not in this one.
    prose = re.sub(r"^(```|~~~)[\s\S]*?^\1[ \t]*$", "", body, flags=re.M)
    for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", prose):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean = target.split("#", 1)[0].strip()
        if not clean:
            continue
        if "\\" in clean:
            err("windows-path", f"reference {target!r} uses backslashes; paths must be POSIX", fixable=True)
        if not (skill_dir / clean).exists():
            err("broken-reference", f"SKILL.md links to {target!r}, which does not exist")

    for script in sorted(set(re.findall(r"scripts/([A-Za-z0-9_.\-/]+)", body))):
        path = skill_dir / "scripts" / script
        if not path.exists():
            err("broken-script-reference", f"SKILL.md tells the agent to run scripts/{script}, which does not exist")

    return issues


def check_scripts(skill_dir: Path) -> list[Issue]:
    issues: list[Issue] = []
    scripts = skill_dir / "scripts"
    if not scripts.is_dir():
        return issues
    for script in sorted(scripts.rglob("*")):
        if not script.is_file():
            continue
        rel = str(script.relative_to(skill_dir))
        head = script.read_bytes()[:2]
        is_script = script.suffix in {".py", ".sh", ".js", ".mjs", ".ts"}
        if not is_script:
            continue
        if head.startswith(b"#!") and os.access(script, os.X_OK) is False:
            issues.append(
                Issue(skill_dir.name, rel, "error", "script-not-executable", f"{rel} has a shebang but is not +x", fixable=True)
            )
        if not head.startswith(b"#!") and script.suffix in {".py", ".sh"}:
            issues.append(
                Issue(skill_dir.name, rel, "warning", "script-no-shebang", f"{rel} has no shebang; invoke it explicitly")
            )
        if b"\r\n" in script.read_bytes():
            issues.append(
                Issue(skill_dir.name, rel, "error", "crlf", f"{rel} uses CRLF line endings; a shebang line ending \\r fails on Linux", fixable=True)
            )
    return issues


def smoke_test(skill_dir: Path) -> list[Issue]:
    """`--help` must work. A script the agent cannot introspect is a script it guesses at."""
    issues: list[Issue] = []
    scripts = skill_dir / "scripts"
    if not scripts.is_dir():
        return issues
    for script in sorted(scripts.iterdir()):
        if not script.is_file():
            continue
        cmd: list[str] | None = None
        if script.suffix == ".py":
            cmd = [sys.executable, str(script), "--help"]
        elif script.suffix in {".js", ".mjs"}:
            cmd = ["node", str(script), "--help"]
        elif script.suffix == ".sh":
            cmd = ["bash", str(script), "--help"]
        if cmd is None:
            continue
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=tempfile.gettempdir())
        except (OSError, subprocess.TimeoutExpired) as exc:
            issues.append(Issue(skill_dir.name, f"scripts/{script.name}", "error", "smoke-timeout", f"--help failed to run: {exc}"))
            continue
        # argparse exits 0 for --help; tolerate 2 only if usage text appeared.
        ok = proc.returncode == 0 or "usage" in (proc.stdout + proc.stderr).lower()
        if not ok:
            issues.append(
                Issue(
                    skill_dir.name,
                    f"scripts/{script.name}",
                    "error",
                    "smoke-help-failed",
                    f"--help exited {proc.returncode} without usage text: "
                    f"{(proc.stderr or proc.stdout).strip()[:200]}",
                )
            )
    return issues


def fix(skill_dir: Path, frontmatter: dict[str, str], issues: list[Issue], root: Path) -> list[str]:
    """Rewrite the frontmatter for fixable issues. Returns actions taken."""
    actions: list[str] = []
    md = skill_dir / "SKILL.md"
    fixed_map = dict(frontmatter)
    if issues and all(i.code != "frontmatter-missing" for i in issues):
        if "name" not in fixed_map or any(i.code == "name-dir-mismatch" for i in issues):
            fixed_map["name"] = skill_dir.name
            actions.append(f"{skill_dir.name}: name set to directory name")
        if "description" not in fixed_map:
            fixed_map["description"] = (
                "TODO: describe what this skill does AND when to use it, in third person. "
                "Name the triggers a user would actually type."
            )
            actions.append(f"{skill_dir.name}: placeholder description inserted (fill it in)")
        order = [k for k in ("name", "description", "version", "license", "compatibility", "allowed-tools", "metadata") if k in fixed_map]
        order += [k for k in fixed_map if k not in order]
        lines = ["---"]
        for key in order:
            value = str(fixed_map[key]).replace("\n", " ").strip()
            lines.append(f"{key}: {value}")
        lines.append("---")
        text = md.read_text(encoding="utf-8")
        _, body, _ = split_frontmatter(text)
        md.write_text("\n".join(lines) + "\n" + body.lstrip("\n"), encoding="utf-8")
    for issue in issues:
        if not issue.fixable or issue.code not in {"crlf", "script-not-executable", "windows-path"}:
            continue
        # issue.path is repo-relative; strip the leading skill directory.
        parts = Path(issue.path).parts
        target = skill_dir.joinpath(*parts[1:]) if parts and parts[0] == skill_dir.name else root / issue.path
        if issue.code == "crlf" and target.exists() and target.is_file():
            target.write_bytes(target.read_bytes().replace(b"\r\n", b"\n"))
            actions.append(f"{issue.path}: CRLF -> LF")
        elif issue.code == "script-not-executable" and target.exists():
            target.chmod(target.stat().st_mode | 0o111)
            actions.append(f"{issue.path}: +x")
        elif issue.code == "windows-path":
            actions.append(f"{issue.path}: backslashes need a human; report as manual")
    return actions


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="validate_skills.py", description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=".", help="repository root to scan (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable report on stdout")
    ap.add_argument("--fix", action="store_true", help="rewrite fixable frontmatter and file modes")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--no-smoke", action="store_true", help="skip running each script's --help")
    ap.add_argument("--only", default="", help="validate only these skill names (comma-separated)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    mds = find_skills(root)
    if args.only:
        wanted = {n.strip() for n in args.only.split(",") if n.strip()}
        mds = [m for m in mds if m.parent.name in wanted]
        if missing := wanted - {m.parent.name for m in mds}:
            print(f"error: no skill named {', '.join(sorted(missing))} under {root}", file=sys.stderr)
            return 2
    if not mds:
        print(f"error: no SKILL.md found under {root}", file=sys.stderr)
        return 2

    all_issues: list[Issue] = []
    skills_report = []
    fix_actions: list[str] = []
    for md in mds:
        skill_dir = md.parent
        text = md.read_text(encoding="utf-8", errors="replace")
        block, body, notes = split_frontmatter(text)
        frontmatter: dict[str, str] = {}
        if block is not None:
            frontmatter, yaml_notes = parse_simple_yaml(block)
            notes += yaml_notes
        issues = check(frontmatter, body, skill_dir, root)
        for note in notes:
            issues.append(Issue(skill_dir.name, str(md.relative_to(root)), "warning", "frontmatter-parse", note))
        issues += check_scripts(skill_dir)
        if not args.no_smoke:
            issues += smoke_test(skill_dir)

        if args.fix:
            fix_actions += fix(skill_dir, frontmatter, issues, root)
            issues = [i for i in issues if not i.fixable]

        errors = [i for i in issues if i.level == "error"]
        warnings = [i for i in issues if i.level == "warning"]
        all_issues += issues
        skills_report.append(
            {
                "skill": skill_dir.name,
                "path": str(skill_dir.relative_to(root)),
                "name": frontmatter.get("name", ""),
                "descriptionChars": len(frontmatter.get("description", "")),
                "bodyLines": len(body.split("\n")),
                "errors": len(errors),
                "warnings": len(warnings),
                "issues": [i.as_dict() for i in issues],
            }
        )

    error_count = sum(1 for i in all_issues if i.level == "error")
    warn_count = sum(1 for i in all_issues if i.level == "warning")
    failed = error_count > 0 or (args.strict and warn_count > 0)

    if args.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "skills": len(skills_report),
                    "errors": error_count,
                    "warnings": warn_count,
                    "fixed": fix_actions,
                    "ok": not failed,
                    "results": skills_report,
                },
                indent=2,
            )
        )
    else:
        for report in skills_report:
            status = "FAIL" if report["errors"] else ("warn" if report["warnings"] else "ok")
            print(
                f"[{status:>4}] {report['skill']:<24} "
                f"{report['errors']} error(s), {report['warnings']} warning(s) · "
                f"{report['descriptionChars']} desc chars · {report['bodyLines']} body lines"
            )
            for issue in report["issues"]:
                flag = "x" if issue["level"] == "error" else "~"
                fixer = " (fixable)" if issue["fixable"] else ""
                print(f"        {flag} {issue['code']}: {issue['message']}{fixer}")
        if fix_actions:
            print("\nfixed:")
            for action in fix_actions:
                print(f"  - {action}")
        print(f"\n{len(skills_report)} skill(s): {error_count} error(s), {warn_count} warning(s)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
