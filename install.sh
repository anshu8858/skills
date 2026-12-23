#!/usr/bin/env bash
# Install these Agent Skills without npm, pnpm, or the skills CLI.
#
#   ./install.sh [-a DIR] [-s SKILL[,SKILL]] [--list] [--force] [--copy]
#   curl -fsSL https://raw.githubusercontent.com/anshu8858/skills/main/install.sh | bash
#
# Copies skills/<name> into an agent-skills directory. Default target is the
# current project's .github/skills (which VS Code Copilot reads); -a ~/.agents/skills
# installs globally for every agent that reads the universal directory.
#
# Why this exists: `npx skills add` is the right tool when you have node, and
# `npm i -D @anshu8858/skills && npx skills sync` is the right tool when a repo
# already tracks dependencies. This is the fallback for a locked-down box, a
# container with no registry access, or CI in an air-gapped runner.
#
# It never overwrites: an existing skill directory is skipped unless --force,
# because a locally-edited skill is someone's working state.
#
# Exit codes: 0 installed/nothing to do · 1 refused (existing skill) · 2 usage
set -euo pipefail

usage() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; }

REPO_ROOT=""
AGENT_DIR=""
SELECT=""
FORCE=0
LINK=1

# --- Where do the skills come from? -------------------------------------------
# Running from a clone: use the clone. Running through curl|bash: no script file
# exists, so clone to a temp directory that is removed on exit.
script_dir() {
  local src=${BASH_SOURCE[0]:-$0}
  [ -f "$src" ] || return 1
  cd "$(dirname "$src")" && pwd
}

if REPO_ROOT=$(script_dir 2>/dev/null) && [ -d "$REPO_ROOT/skills" ]; then
  CLEANUP=""
else
  command -v git >/dev/null || { echo "error: no local checkout and git is not installed" >&2; exit 2; }
  REPO_ROOT=$(mktemp -d)
  CLEANUP=$REPO_ROOT
  trap '[ -n "${CLEANUP:-}" ] && rm -rf "$CLEANUP"' EXIT
  git clone --quiet --depth 1 https://github.com/anshu8858/skills.git "$REPO_ROOT"
fi

# --- args ---------------------------------------------------------------------
for arg in "$@"; do
  case $arg in
    -h|--help) usage; exit 0 ;;
  esac
done

while [ $# -gt 0 ]; do
  case $1 in
    -a|--agent-dir) AGENT_DIR=$2; shift 2 ;;
    -s|--skills)    SELECT=$2; shift 2 ;;
    --force)        FORCE=1; shift ;;
    --copy)         LINK=0; shift ;;
    --list)
      for d in "$REPO_ROOT"/skills/*/; do
        [ -f "$d/SKILL.md" ] && printf '%s\t%s\n' "$(basename "$d")" "$(dirname "$d")"
      done
      exit 0 ;;
    -h|--help)      usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$AGENT_DIR" ]; then
  if [ -d .git ] || [ -d .github ]; then
    AGENT_DIR=".github/skills"
    echo "installing into .github/skills (project scope, VS Code Copilot)"
  else
    AGENT_DIR="$HOME/.agents/skills"
    echo "no git repo here; installing into $AGENT_DIR (global)"
  fi
fi

# --- install ------------------------------------------------------------------
mkdir -p "$AGENT_DIR"
AGENT_DIR=$(cd "$AGENT_DIR" && pwd)

want() { [ -z "$SELECT" ] || [[ ",$SELECT," == *",$1,"* ]]; }

installed=0; skipped=0; installed_names=""
for dir in "$REPO_ROOT"/skills/*/; do
  name=$(basename "$dir")
  [ -f "$dir/SKILL.md" ] || continue
  want "$name" || continue
  dest="$AGENT_DIR/$name"
  if [ -e "$dest" ] && [ "$FORCE" -ne 1 ]; then
    echo "  = $name  (exists at $dest; --force to replace)"
    skipped=$((skipped + 1))
    continue
  fi
  [ -e "$dest" ] && rm -rf "$dest"
  if [ "$LINK" -eq 1 ] && ln -s "$dir" "$dest" 2>/dev/null; then
    echo "  + $name -> $dir"
  else
    cp -R "$dir" "$dest"
    echo "  + $name (copied) $dest"
  fi
  installed=$((installed + 1))
  installed_names="${installed_names:+$installed_names,}$name"
done

if [ "$installed" -eq 0 ] && [ "$skipped" -eq 0 ]; then
  echo "error: nothing matched. Available:" >&2
  ls "$REPO_ROOT/skills" >&2
  exit 2
fi

echo
echo "installed $installed, skipped $skipped. Verify the installed copy with:"
echo "  python3 \"$REPO_ROOT/scripts/validate_skills.py\" \"$AGENT_DIR\" --strict --only $installed_names"
echo
echo "The agent must be restarted to pick a new skill up: VS Code reload window,"
echo "or exit and relaunch the CLI. A symlink points at this clone, so moving or"
echo "deleting it breaks the install — pass --copy for a standalone copy."

[ "$skipped" -gt 0 ] && exit 1
exit 0
