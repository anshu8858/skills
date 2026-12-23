#!/usr/bin/env node
/**
 * Capture README-ready screenshots (and optionally a video) from a running app,
 * driven by a declarative step file. No framework assumptions.
 *
 *   capture.mjs <steps.json> [--out DIR] [--dry-run] [--json] [--step NAME]
 *                            [--headed] [--keep-open ms] [--base-url URL]
 *
 * Exit codes: 0 ok · 1 capture failed · 2 bad usage/step file · 3 playwright missing
 */

import { mkdir, readFile, stat } from "node:fs/promises";
import { readFileSync } from "node:fs";
import path from "node:path";
import process from "node:process";

const STEP_KEYS = new Set([
  "name", "goto", "click", "dblclick", "hover", "fill", "type", "press", "select",
  "check", "uncheck", "waitFor", "waitForSelector", "waitForUrl", "settle", "sleep",
  "screenshot", "caption", "annotate", "scrollIntoView", "evaluate", "pressSequentially",
  "viewport", "headers", "scrollTo", "expectSelector", "expectText", "repeat", "comment",
]);

function parseArgs(argv) {
  const opts = { out: "screenshots", json: false, dryRun: false, headed: false };
  const rest = [];
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--out") opts.out = argv[++i];
    else if (a === "--dry-run" || a === "--validate") opts.dryRun = true;
    else if (a === "--json") opts.json = true;
    else if (a === "--headed") opts.headed = true;
    else if (a === "--step") opts.onlyStep = argv[++i];
    else if (a === "--base-url") opts.baseUrl = argv[++i];
    else if (a === "--keep-open") opts.keepOpen = Number(argv[++i]);
    else if (a === "-h" || a === "--help") { printHelp(); process.exit(0); }
    else if (a.startsWith("-")) fail(`unknown flag ${a}`, 2);
    else rest.push(a);
  }
  if (rest.length !== 1) fail("expected exactly one step file: capture.mjs <steps.json>", 2);
  opts.stepsFile = rest[0];
  return opts;
}

function printHelp() {
  const source = readFileSync(new URL(import.meta.url), "utf8");
  const banner = /\/\*\*\n([\s\S]*?)\*\//.exec(source);
  console.log(banner ? banner[1].replace(/^\s*\* ?/gm, "").trim() : "capture.mjs <steps.json> [flags]");
  console.log(`
Step file shape (see assets/steps.example.json and references/step-file.md):
  baseUrl, viewport {width,height}, deviceScaleFactor, video {out,width,height},
  optional: locale, timezoneId, colorScheme, timeout

Each step may use: ${[...STEP_KEYS].join(", ")}

Examples:
  capture.mjs screenshots/steps.json --dry-run      # validate without a browser
  capture.mjs screenshots/steps.json --out docs/screenshots
  capture.mjs screenshots/steps.json --step dashboard --headed
`);
}

function fail(message, code = 1) {
  console.error(`error: ${message}`);
  process.exit(code);
}

/** Structural validation that needs no browser. Keeps --dry-run honest. */
function validateStepFile(doc, fileLabel) {
  const errors = [];
  const warnings = [];
  if (typeof doc !== "object" || doc === null || Array.isArray(doc)) {
    errors.push(`${fileLabel}: top level must be an object`);
    return { errors, warnings };
  }
  if (!Array.isArray(doc.steps) || doc.steps.length === 0) {
    errors.push(`${fileLabel}: "steps" must be a non-empty array`);
  }
  const baseUrl = doc.baseUrl;
  if (typeof baseUrl !== "string" || !/^https?:\/\//.test(baseUrl)) {
    errors.push(`${fileLabel}: "baseUrl" must be an http(s) URL`);
  }
  if (doc.viewport) {
    const { width, height } = doc.viewport;
    if (!Number.isInteger(width) || !Number.isInteger(height) || width < 320 || height < 240) {
      errors.push(`${fileLabel}: viewport must be integers, at least 320x240 (got ${width}x${height})`);
    }
    if (width * (doc.deviceScaleFactor ?? 1) > 3840) {
      warnings.push(`${fileLabel}: viewport times deviceScaleFactor exceeds 3840px; output will be very large`);
    }
  }
  if (doc.video && typeof doc.video.out !== "string") {
    errors.push(`${fileLabel}: video.out must be a path when a video block is present`);
  }
  if (doc.video && !/\.(webm|mp4)$/i.test(doc.video.out ?? "")) {
    warnings.push(`${fileLabel}: video.out should end in .webm or .mp4`);
  }

  const seen = new Set();
  (doc.steps ?? []).forEach((step, index) => {
    const at = `steps[${index}]${step?.name ? ` "${step.name}"` : ""}`;
    if (typeof step !== "object" || step === null) { errors.push(`${at}: must be an object`); return; }
    for (const key of Object.keys(step)) {
      if (!STEP_KEYS.has(key)) warnings.push(`${at}: unknown key "${key}" (ignored at runtime)`);
    }
    if (step.name) {
      if (seen.has(step.name)) errors.push(`${at}: duplicate step name ${step.name}`);
      seen.add(step.name);
      if (!/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(step.name)) {
        errors.push(`${at}: name must be filename-safe ([A-Za-z0-9._-])`);
      }
    } else {
      warnings.push(`${at}: no name; screenshot would be numbered only`);
    }
    if (typeof step.fill === "object" && step.fill !== null) {
      for (const [selector, value] of Object.entries(step.fill)) {
        if (typeof value === "string" && /@(example\.com|localhost)/i.test(value) === false && /pass|secret|token|key/i.test(selector)) {
          warnings.push(`${at}: fill of "${selector}" looks like a real credential; committed step files should only hold throwaway seed credentials`);
          break;
        }
      }
    }
    if (step.screenshot === true && !step.waitFor && !step.waitForSelector && index > 0) {
      warnings.push(`${at}: screenshots immediately after a navigation without waitFor; frame may be half-rendered`);
    }
    if (!step.goto && !step.click && !step.press && !step.type && !step.evaluate && !step.waitFor && !step.waitForSelector && !step.scrollTo && !step.hover && !step.select && !step.check && index === 0) {
      warnings.push(`${at}: first step performs no action`);
    }
  });

  if (!seen.size && Array.isArray(doc.steps)) warnings.push(`${fileLabel}: no step is named`);
  const shots = (doc.steps ?? []).filter((s) => s && s.screenshot).length;
  if (shots > 12) warnings.push(`${fileLabel}: ${shots} screenshot steps; a README reel reads better with 6-10 states`);
  return { errors, warnings };
}

async function exists(p) {
  try { await stat(p); return true; } catch { return false; }
}

/** Resolve Playwright from the target repo first, then this repo, then npx. */
async function loadPlaywright(cwd) {
  const candidates = [
    path.join(cwd, "node_modules", "playwright"),
    path.join(cwd, "node_modules", "@playwright", "test"),
  ];
  for (const candidate of candidates) {
    if (await exists(candidate)) {
      const mod = await import(`file://${candidate}`);
      return { chromium: mod.chromium ?? mod.default?.chromium };
    }
  }
  try {
    const mod = await import("playwright");
    return { chromium: mod.chromium };
  } catch { /* fall through to a clear error */ }
  try {
    const mod = await import("@playwright/test");
    return { chromium: mod.chromium };
  } catch { /* fall through to a clear error */ }
  return null;
}

function withoutRepeat(step) {
  const { repeat, ...rest } = step;
  void repeat;
  return rest;
}

function label(step, index) {
  return step?.name ?? String(index).padStart(2, "0");
}

async function runStep(page, step, index, ctx) {
  const { out, results } = ctx;
  const name = label(step, index);
  const t0 = Date.now();

  if (step.comment) { console.log(`  # ${name}: ${step.comment}`); results.push({ step: name, comment: true }); return; }
  const rounds = Math.max(1, Number(step.repeat) || 1);
  for (let round = 1; round < rounds; round += 1) {
    await runStep(page, withoutRepeat(step), Number(`${index}${round}`), ctx);
  }
  step = withoutRepeat(step);

  if (step.headers) await page.setExtraHTTPHeaders(step.headers);
  if (step.viewport) await page.setViewportSize(step.viewport);
  if (step.goto) await page.goto(resolveUrl(ctx.baseUrl, step.goto), { waitUntil: "domcontentloaded" });
  if (step.waitForUrl) await page.waitForURL(typeof step.waitForUrl === "string" ? resolveUrl(ctx.baseUrl, step.waitForUrl) : step.waitForUrl);

  for (const [selector, value] of Object.entries(step.fill ?? {})) {
    await page.locator(selector).first().fill(String(value));
  }
  if (step.type) await page.locator(step.type.selector).first().pressSequentially(step.type.text, { delay: step.type.delay ?? 12 });
  if (step.pressSequentially) await page.locator(step.pressSequentially.selector).first().pressSequentially(step.pressSequentially.text);
  if (step.click) await page.locator(step.click).first().click();
  if (step.dblclick) await page.locator(step.dblclick).first().dblclick();
  if (step.hover) await page.locator(step.hover).first().hover();
  if (step.check) await page.locator(step.check).first().check();
  if (step.uncheck) await page.locator(step.uncheck).first().uncheck();
  if (step.select) await page.locator(step.select.selector).first().selectOption(step.select.value);
  if (step.press) await page.keyboard.press(step.press);
  if (step.scrollIntoView) await page.locator(step.scrollIntoView).first().scrollIntoViewIfNeeded();
  if (step.scrollTo) await page.evaluate(([x, y]) => window.scrollTo({ left: x, top: y, behavior: "instant" }), step.scrollTo);
  if (step.evaluate) await page.evaluate(step.evaluate);

  if (step.waitFor) await page.waitForSelector(step.waitFor, { timeout: step.timeout ?? 15000 });
  if (step.waitForSelector) await page.waitForSelector(step.waitForSelector.waitFor, { timeout: step.waitForSelector.timeout ?? 15000 });

  // Hard assertions: a quiet "green" capture of the wrong page is the worst outcome.
  if (step.expectSelector) await expectVisible(page, step.expectSelector, name);
  if (step.expectText) {
    const content = await page.locator(step.expectText.selector ?? "body").first().innerText();
    if (!content.includes(step.expectText.text)) {
      throw new Error(`step "${name}" expected text ${JSON.stringify(step.expectText.text)} in ${step.expectText.selector ?? "body"}`);
    }
  }

  const settle = step.settle ?? step.sleep;
  if (settle) await page.waitForTimeout(settle);

  if (step.annotate) {
    await page.evaluate((ann) => {
      const style = document.getElementById("__capture_annotate") ?? (() => {
        const el = document.createElement("style");
        el.id = "__capture_annotate";
        el.textContent = `.__cap_box{position:absolute;border:2px solid #f97316;border-radius:8px;pointer-events:none;z-index:2147483000;box-shadow:0 0 0 9999px rgba(0,0,0,.18)}
.__cap_label{position:absolute;background:#f97316;color:#111;font:600 13px/1.4 system-ui,sans-serif;padding:3px 9px;border-radius:6px;z-index:2147483001;pointer-events:none}`;
        document.head.append(el);
        return el;
      })();
      void style;
      const el = ann.box ? document.querySelector(ann.box) : null;
      if (el) {
        const r = el.getBoundingClientRect();
        const box = document.createElement("div");
        box.className = "__cap_box";
        Object.assign(box.style, { top: `${r.top + scrollY - 6}px`, left: `${r.left + scrollX - 6}px`, width: `${r.width + 12}px`, height: `${r.height + 12}px` });
        document.body.append(box);
        if (ann.label) {
          const lab = document.createElement("div");
          lab.className = "__cap_label";
          lab.textContent = ann.label;
          Object.assign(lab.style, { top: `${r.top + scrollY - 34}px`, left: `${r.left + scrollX}px` });
          document.body.append(lab);
        }
      }
    }, step.annotate);
  }

  if (step.screenshot) {
    const file = path.join(out, `${String(results.filter((r) => r.screenshot).length + 1).padStart(2, "0")}-${name}.png`);
    await page.screenshot({ path: file, fullPage: Boolean(step.screenshot === "full" || step.fullPage) });
    results.push({ step: name, screenshot: path.relative(out, file), ms: Date.now() - t0 });
    console.log(`  ✓ ${name} → ${path.basename(file)}`);
    return;
  }
  results.push({ step: name, ms: Date.now() - t0 });
  console.log(`  · ${name}`);
}

async function expectVisible(page, selector, name) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const text = await loc.innerText().catch(() => "");
  if (!text.trim()) throw new Error(`step "${name}": ${selector} is visible but empty — the screen did not load data`);
}

function resolveUrl(baseUrl, target) {
  if (/^https?:\/\//.test(target)) return target;
  return new URL(target.replace(/^\//, ""), baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`).toString();
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!(await exists(opts.stepsFile))) fail(`step file not found: ${opts.stepsFile}`, 2);

  let doc;
  try {
    doc = JSON.parse(await readFile(opts.stepsFile, "utf8"));
  } catch (err) {
    fail(`${opts.stepsFile} is not valid JSON: ${err.message}`, 2);
  }

  const { errors, warnings } = validateStepFile(doc, path.basename(opts.stepsFile));
  for (const w of warnings) console.warn(`warning: ${w}`);
  if (errors.length) {
    for (const e of errors) console.error(`error: ${e}`);
    process.exit(2);
  }
  if (opts.baseUrl) doc.baseUrl = opts.baseUrl;

  if (opts.dryRun) {
    const shots = doc.steps.filter((s) => s.screenshot).length;
    const report = { ok: true, steps: doc.steps.length, screenshots: shots, video: doc.video?.out ?? null, baseUrl: doc.baseUrl, warnings };
    console.log(opts.json ? JSON.stringify(report, null, 2) : `step file valid: ${doc.steps.length} steps, ${shots} screenshots${doc.video ? `, video → ${doc.video.out}` : ""}`);
    return;
  }

  const chromium = (await loadPlaywright(process.cwd()))?.chromium;
  if (!chromium) {
    fail(
      "playwright is not installed here. Run `npx playwright install --with-deps chromium` " +
      "in the repo that contains your app (or add playwright as a devDependency), then retry. " +
      "Use --dry-run to validate the step file without a browser.",
      3,
    );
  }

  await mkdir(opts.out, { recursive: true });
  const browser = await chromium.launch({ headless: !opts.headed, args: ["--force-color-profile=srgb", "--font-render-hinting=none"] });
  const context = await browser.newContext({
    viewport: doc.viewport ?? { width: 1440, height: 900 },
    deviceScaleFactor: doc.deviceScaleFactor ?? 2,
    locale: doc.locale ?? "en-US",
    timezoneId: doc.timezoneId ?? "UTC",
    colorScheme: doc.colorScheme ?? "dark",
    reducedMotion: "reduce",
    recordVideo: doc.video
      ? { dir: path.dirname(path.resolve(opts.out, path.basename(doc.video.out))) || ".", size: { width: doc.video.width ?? 1280, height: doc.video.height ?? 800 } }
      : undefined,
  });
  const page = await context.newPage();
  const results = [];
  const ctx = { baseUrl: doc.baseUrl, out: opts.out, results };

  let failed = null;
  const steps = opts.onlyStep ? doc.steps.filter((s) => s.name === opts.onlyStep) : doc.steps;
  if (opts.onlyStep && steps.length === 0) fail(`no step named ${opts.onlyStep}`, 2);

  console.log(`capturing ${steps.length} step(s) from ${doc.baseUrl} → ${opts.out}`);
  try {
    for (const [index, step] of steps.entries()) {
      await runStep(page, step, index, ctx);
    }
  } catch (err) {
    failed = err;
    const debug = path.join(opts.out, "DEBUG-failure.png");
    await page.screenshot({ path: debug }).catch(() => {});
    console.error(`error: ${err.message.split("\n")[0]}`);
    console.error(`  debug frame: ${debug}`);
  }

  if (doc.video) {
    // Playwright names videos by context; rename to the requested path.
    const video = page.video();
    if (video) {
      const target = path.isAbsolute(doc.video.out) ? doc.video.out : path.join(opts.out, path.basename(doc.video.out));
      await video.saveAs(path.join(opts.out, path.basename(target))).catch((e) => console.warn(`warning: video not saved (${e.message.split("\n")[0]})`));
      await video.delete().catch(() => {});
    }
  }
  if (opts.keepOpen) {
    console.log(`keeping browser open for ${opts.keepOpen}ms`);
    await new Promise((r) => setTimeout(r, opts.keepOpen));
  }
  await browser.close();

  const shots = results.filter((r) => r.screenshot);
  const report = { ok: !failed, baseUrl: doc.baseUrl, out: opts.out, results, screenshots: shots.length, warnings };
  if (opts.json) console.log(JSON.stringify(report, null, 2));
  else console.log(`${shots.length} screenshot(s) written to ${opts.out}${doc.video ? ` + ${path.basename(doc.video.out)}` : ""}`);
  if (failed) process.exit(1);
}

await main();
