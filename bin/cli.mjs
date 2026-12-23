#!/usr/bin/env node
/**
 * anshu-skills — install, list and validate the skills in this package.
 *
 * A zero-dependency helper for people who arrive through npm instead of the
 * skills CLI. It does not reimplement `npx skills`: it does the three things that
 * are fiddly by hand — find the skills that shipped with this package, copy them
 * into an agent directory without clobbering a locally-edited one, and run the
 * Python validator over the result.
 *
 *   npx @anshu8858/skills list
 *   npx @anshu8858/skills add repo-launch-kit --agent .github/skills
 *   npx @anshu8858/skills validate --strict
 *   npx @anshu8858/skills audit . --min-score 85
 *
 * Exit codes: 0 ok · 1 refused or a check failed · 2 usage error · 3 python missing
 */

import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const PKG_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SKILLS_DIR = path.join(PKG_ROOT, "skills");

/**
 * Verified on a real machine: VS Code Copilot reads .github/skills (project) and
 * ~/.copilot/skills (user); ~/.agents/skills is the universal location that
 * several agents read. Anything not listed here is treated as a literal path.
 */
const AGENT_DIRS = {
  copilot: ".github/skills",
  "claude-code": ".claude/skills",
  claude: ".claude/skills",
  codex: ".codex/skills",
  cursor: ".cursor/skills",
  opencode: ".config/opencode/skills",
  universal: ".agents/skills",
  agents: ".agents/skills",
};

const GLOBAL_DIRS = {
  copilot: ".copilot/skills",
  "claude-code": ".claude/skills",
  claude: ".claude/skills",
  codex: ".codex/skills",
  cursor: ".cursor/skills",
  opencode: ".config/opencode/skills",
  universal: ".agents/skills",
  agents: ".agents/skills",
};

const USAGE = `anshu-skills — install, list and validate the bundled Agent Skills

  list [--json]                     show the skills in this package
  add [name...]                     copy skills into an agent directory
      [--agent DIR|id] [--global] [--force] [--json]
  validate [--strict] [dir]         run scripts/validate_skills.py
      [--json] [--fix] [--no-smoke] [--only a,b]
  audit [dir] [args...]             run repo-launch-kit/scripts/audit_repo.py
  check-readme [paths...] [args...] run repo-launch-kit/scripts/check_readme.py
  index [--write]                   check (or regenerate) SKILL_INDEX.yml

  new NAME [--dir D] [--scripts] [--references] [--assets]
  help

audit, check-readme, validate and new forward their arguments - including --help -
to the script they wrap, so run those to see that script's real flags.

With no --agent, the target is .github/skills inside a git repo (what VS Code
Copilot reads) or ~/.agents/skills outside one. --agent accepts a path or one of:
${Object.keys(AGENT_DIRS).sort().join(", ")}.

--global installs to the user directory for that agent instead of the project.
Nothing is ever overwritten: an existing skill is skipped unless --force, and a
skip exits 1 so a script can notice.
`;

function fail(msg, code = 2) {
  console.error(`error: ${msg}`);
  process.exit(code);
}

function findSkills(dir = SKILLS_DIR) {
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir, { withFileTypes: true })
    // Dirent.isDirectory() is false for a symlink, and installers symlink skills
    // by default; stat through it so an install target is listable too.
    .filter(
      (e) =>
        (e.isDirectory() || e.isSymbolicLink()) &&
        fs.existsSync(path.join(dir, e.name, "SKILL.md"))
    )
    .map((e) => ({ name: e.name, dir: path.join(dir, e.name) }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** `name:` or `description:` from frontmatter; handles folded `>-` scalars. */
function frontmatter(block, key) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(block);
  if (!m) return null;
  const body = m[1];
  const line = new RegExp("^" + key + ":[ \\t]*(.*)$", "m").exec(body);
  if (!line) return null;
  const inline = line[1].trim();
  if (!/^[>|][-+]?$/.test(inline)) return inline.replace(/^["']|["']$/g, "");
  // Folded scalar: the value is the indented block that follows the key.
  const after = body.slice(line.index + line[0].length + 1);
  const cont = /^(?:[ \t]{2,}[^\r\n]*(?:\r?\n[ \t]{2,}[^\r\n]*)*)/.exec(after);
  return cont ? cont[0].replace(/\s+/g, " ").trim() : "";
}

/** Same lookup as frontmatter(), but the key may be nested under `metadata:`. */
function metadataField(block, key) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(block);
  if (!m) return null;
  const line = new RegExp("^[ \\t]+" + key + ":[ \\t]*(.*)$", "m").exec(m[1]);
  return line ? line[1].trim().replace(/^["']|["']$/g, "") : null;
}

/**
 * Everything on the command line after the sub-command, verbatim.
 *
 * --agent is this CLI's own flag, so the two options that follow it are removed;
 * every other token is handed to the script untouched.
 */
function rawAfter(consumedValueFlags = []) {
  const argv = process.argv.slice(2);
  const out = argv.slice(argv.findIndex((a) => !a.startsWith("-")) + 1);
  const drop = new Set(consumedValueFlags);
  const kept = [];
  for (let i = 0; i < out.length; i += 1) {
    if (drop.has(out[i])) {
      i += 1;
      continue;
    }
    kept.push(out[i]);
  }
  return kept.filter((a) => a !== "--");
}

function findPython() {
  for (const bin of ["python3", "python"]) {
    try {
      execFileSync(bin, ["-c", "import sys"], { stdio: "ignore" });
      return bin;
    } catch {
      /* try the next candidate */
    }
  }
  return null;
}

function runScript(script, args) {
  const py = findPython();
  if (!py) fail("python3 3.9+ is required for this command and was not found on PATH", 3);
  if (!fs.existsSync(script)) fail(`not bundled in this package: ${path.relative(PKG_ROOT, script)}`);
  const res = spawnSync(py, [script, ...args], { stdio: "inherit" });
  if (res.error) fail(res.error.message);
  process.exit(res.status ?? 1);
}

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name === ".DS_Store") continue;
    const from = path.join(src, entry.name);
    const to = path.join(dest, entry.name);
    if (entry.isDirectory()) copyDir(from, to);
    else {
      fs.copyFileSync(from, to);
      // npm strips the executable bit from some tarballs; a script that lost +x
      // fails validate_skills.py for a reason nobody can guess from the message.
      if (/\.(py|sh|mjs)$/.test(entry.name)) fs.chmodSync(to, 0o755);
    }
  }
}

function resolveAgentDir(flags) {
  const raw = flags.agent;
  if (!raw) {
    const inRepo = fs.existsSync(".git") || fs.existsSync(".github");
    return flags.global || !inRepo
      ? path.join(os.homedir(), ".agents", "skills")
      : path.resolve(".github", "skills");
  }
  if (flags.global) {
    const rel = GLOBAL_DIRS[raw] ?? (path.isAbsolute(raw) ? null : raw.replace(/^\.[\\/]/, ""));
    if (rel === null) return path.resolve(raw);
    return path.join(os.homedir(), rel);
  }
  return AGENT_DIRS[raw] && !raw.includes("/") ? path.resolve(AGENT_DIRS[raw]) : path.resolve(raw);
}

/**
 * Regenerate SKILL_INDEX.yml from the frontmatter of each skills/NAME/SKILL.md.
 *
 * The index is optional metadata (skills-npm discovers files under skills/
 * without it), which is exactly why it must be generated: a hand-maintained
 * copy drifts, and a drifted index is worse than none. Version and paths come
 * from package.json and the filesystem; keywords come from metadata.triggers.
 */
function buildIndex(packageRoot = PKG_ROOT) {
  const pkg = JSON.parse(fs.readFileSync(path.join(packageRoot, "package.json"), "utf8"));
  const skills = findSkills(path.join(packageRoot, "skills"));
  if (!skills.length) fail(`no skills found in ${path.join(packageRoot, "skills")}`, 1);

  const lines = [];
  lines.push(
    "# Skills shipped in this package, under the skills-npm layout convention",
    "# (https://github.com/antfu/skills-npm). Everything in skills/ is discovered",
    "# automatically, so this index is metadata on top, not a registry: a wrong entry",
    "# here must never be the reason a skill goes missing. Regenerate with:",
    "#   node bin/cli.mjs index --write",
    "#",
    "# Git tags follow ${name}/v${version}; `tier` records how strongly an agent should",
    "# prefer this skill over ad-hoc work, and is not read by any installer today.",
    "",
    "skills:",
  );
  for (const skill of skills) {
    const block = fs.readFileSync(path.join(skill.dir, "SKILL.md"), "utf8");
    const name = frontmatter(block, "name") || skill.name;
    const description = (frontmatter(block, "description") || "").replace(/\s+/g, " ").trim();
    const triggers = metadataField(block, "triggers") || "";
    const rel = path.relative(packageRoot, skill.dir).split(path.sep).join("/");
    if (name !== skill.name) {
      console.error(`warning: ${skill.dir}: frontmatter name "${name}" != directory name "${skill.name}"`);
    }
    lines.push(`  - name: ${name}`);
    lines.push(`    path: ${rel}`);
    lines.push(`    version: ${pkg.version}`);
    lines.push(`    description: ${quote(description)}`);
    lines.push("    tier: recommended");
    lines.push("    platforms:");
    for (const p of ["claude-code", "copilot", "codex", "cursor", "opencode"]) lines.push(`      - ${p}`);
    const keywords = [...new Set(triggers.split(",").map((t) => t.trim()).filter(Boolean))];
    if (keywords.length) {
      lines.push("    keywords:");
      for (const k of keywords) lines.push(`      - ${quote(k)}`);
    }
  }
  return `${lines.join("\n")}\n`;
}

/** Quote a scalar only when YAML would otherwise misread it. */
function quote(value) {
  if (value === "") return '""';
  if (/^[\w./-]+$/.test(value)) return value;
  return JSON.stringify(value);
}

/** Hand-rolled because adding commander to install a skill is the absurd part. */
function parseArgs(argv) {
  const flags = { _: [] };
  const boolean = new Set(["strict", "json", "global", "force", "copy", "help", "scripts", "references", "assets"]);
  const short = { a: "agent", s: "skills", g: "global", f: "force", h: "help", d: "dir" };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--") {
      flags._.push(...argv.slice(i + 1));
      break;
    }
    if (a.startsWith("--")) {
      const eq = a.indexOf("=");
      if (eq > -1) {
        flags[a.slice(2, eq)] = a.slice(eq + 1);
        continue;
      }
      const key = a.slice(2);
      if (boolean.has(key)) flags[key] = true;
      else if (i + 1 < argv.length && !argv[i + 1].startsWith("-")) {
        flags[key] = argv[i + 1];
        i += 1;
      } else flags[key] = true;
    } else if (/^-[a-z]$/.test(a)) {
      const key = short[a[1]];
      if (!key) fail(`unknown flag ${a}`);
      if ((key === "agent" || key === "skills" || key === "dir") && i + 1 < argv.length) {
        flags[key] = argv[i + 1];
        i += 1;
      } else flags[key] = true;
    } else {
      flags._.push(a);
    }
  }
  return flags;
}

function cmdAdd(flags) {
  const skills = findSkills();
  if (!skills.length) fail(`no skills found in ${SKILLS_DIR} — was the package published without skills/?`, 1);

  const wanted = (flags.skills ? String(flags.skills).split(",") : flags._).filter(Boolean);
  const unknown = wanted.filter((w) => !skills.some((s) => s.name === w));
  if (unknown.length) {
    console.error(`error: no such skill: ${unknown.join(", ")}\navailable: ${skills.map((s) => s.name).join(", ")}`);
    process.exit(2);
  }
  const picked = wanted.length ? skills.filter((s) => wanted.includes(s.name)) : skills;

  const dest = resolveAgentDir(flags);
  fs.mkdirSync(dest, { recursive: true });

  const report = [];
  for (const skill of picked) {
    const target = path.join(dest, skill.name);
    const block = fs.readFileSync(path.join(skill.dir, "SKILL.md"), "utf8");
    const declared = frontmatter(block, "name");
    if (declared && declared !== skill.name) {
      console.error(`warning: ${skill.name}: frontmatter name is "${declared}"; strict hosts refuse to load the skill`);
    }
    if (fs.existsSync(target) && !flags.force) {
      report.push({ name: skill.name, target, status: "skipped-exists" });
      continue;
    }
    if (fs.existsSync(target)) fs.rmSync(target, { recursive: true, force: true });
    copyDir(skill.dir, target);
    report.push({ name: skill.name, target, status: "installed" });
  }

  if (flags.json) {
    console.log(JSON.stringify({ dest, report }, null, 2));
  } else {
    console.log(`\n  target ${dest}`);
    for (const r of report) console.log(`  ${r.status === "installed" ? "+" : "="} ${r.name} → ${r.target}`);
    const skipped = report.filter((r) => r.status === "skipped-exists").length;
    if (skipped) console.log(`\n  ${skipped} existing skill(s) kept untouched. --force replaces them.`);
    console.log("\n  Reload the agent (VS Code: Developer: Reload Window) so it re-scans.\n");
  }
  process.exit(report.some((r) => r.status === "skipped-exists") ? 1 : 0);
}

function cmdList(flags) {
  const skills = findSkills();
  if (!skills.length) fail(`no skills found in ${SKILLS_DIR}`, 1);
  const version = JSON.parse(fs.readFileSync(path.join(PKG_ROOT, "package.json"), "utf8")).version;
  if (flags.json) {
    console.log(JSON.stringify(
      skills.map((s) => ({
        name: s.name,
        path: path.relative(PKG_ROOT, s.dir),
        version,
        description: frontmatter(fs.readFileSync(path.join(s.dir, "SKILL.md"), "utf8"), "description"),
      })),
      null,
      2,
    ));
    return;
  }
  for (const s of skills) {
    const desc = frontmatter(fs.readFileSync(path.join(s.dir, "SKILL.md"), "utf8"), "description") ?? "";
    console.log(`${s.name}  (v${version})\n  ${desc.slice(0, 96)}${desc.length > 96 ? "…" : ""}`);
  }
}

function main() {
  let [cmd, ...rest] = process.argv.slice(2);
  // `anshu-skills --help` must not be reported as an unknown command. `--help`
  // after a sub-command is different: it belongs to the script being wrapped.
  if (cmd === "-h" || cmd === "--help") {
    cmd = "help";
    rest = [];
  }
  const flags = parseArgs(rest);
  // Sub-commands that wrap a script forward --help to that script, so
  // `anshu-skills audit --help` shows audit_repo.py's real flags, not mine.
  const passthrough = ["audit", "check-readme", "validate", "new"].includes(cmd);
  if (!cmd || cmd === "help" || (flags.help && !passthrough)) {
    process.stdout.write(USAGE);
    process.exit(0);
  }
  switch (cmd) {
    case "list":
    case "ls":
      cmdList(flags);
      return;
    case "add":
    case "install":
      cmdAdd(flags);
      return;
    case "validate": {
      if (flags.help) {
        runScript(path.join(PKG_ROOT, "scripts", "validate_skills.py"), ["--help"]);
        return;
      }
      const args = [];
      if (flags.strict) args.push("--strict");
      if (flags.json) args.push("--json");
      if (flags.fix) args.push("--fix");
      if (flags["no-smoke"]) args.push("--no-smoke");
      if (flags.only) args.push("--only", flags.only);
      if (flags._[0]) args.push(flags._[0]);
      runScript(path.join(PKG_ROOT, "scripts", "validate_skills.py"), args);
      return;
    }
    case "index": {
      const dest = path.join(PKG_ROOT, "SKILL_INDEX.yml");
      const text = buildIndex();
      if (!flags.write) {
        const current = fs.existsSync(dest) ? fs.readFileSync(dest, "utf8") : "";
        if (current === text) {
          console.log(`up to date: ${dest}`);
          return;
        }
        console.error(`out of date: ${dest} (re-run with --write)`);
        process.exit(1);
      }
      fs.writeFileSync(dest, text);
      console.log(`wrote ${dest}`);
      return;
    }
    // audit and check-readme forward their arguments untouched: their flags
    // (--min-score, --offline, --strict) belong to the Python script, and
    // re-parsing them here would silently drop the ones this file has never seen.
    case "audit":
      runScript(path.join(SKILLS_DIR, "repo-launch-kit", "scripts", "audit_repo.py"), rawAfter(["--agent", "-a"]));
      return;
    case "check-readme":
      runScript(path.join(SKILLS_DIR, "repo-launch-kit", "scripts", "check_readme.py"), rawAfter());
      return;
    case "new": {
      if (flags.help) {
        runScript(path.join(PKG_ROOT, "scripts", "new_skill.py"), ["--help"]);
        return;
      }
      const name = flags._[0];
      if (!name) fail("usage: anshu-skills new NAME [--dir D] [--scripts] [--references] [--assets]");
      const args = [name, "--dir", flags.dir || process.cwd()];
      for (const k of ["scripts", "references", "assets"]) if (flags[k]) args.push(`--${k}`);
      runScript(path.join(PKG_ROOT, "scripts", "new_skill.py"), args);
      return;
    }
    default:
      fail(`unknown command "${cmd}"\n\n${USAGE}`);
  }
}

main();
