import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(root, "frontend/index.html"), "utf8");
const css = fs.readFileSync(path.join(root, "frontend/styles.css"), "utf8");
const js = fs.readFileSync(path.join(root, "frontend/app.js"), "utf8");
const iconSvg = fs.readFileSync(path.join(root, "frontend/icon.svg"), "utf8");
const tauriConf = JSON.parse(fs.readFileSync(path.join(root, "src-tauri/tauri.conf.json"), "utf8"));

// 1. Validate JS syntax
new vm.Script(js, { filename: "windows-tauri/frontend/app.js" });

// 2. Validate CSS brace balance
let depth = 0;
for (const ch of css) {
  if (ch === "{") depth++;
  else if (ch === "}") depth--;
  assert.ok(depth >= 0, "Unmatched closing brace in styles.css");
}
assert.equal(depth, 0, "Unclosed brace in styles.css");

// 3. Validate every $("id") in app.js exists in index.html
const htmlIds = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
const jsIds = new Set([...js.matchAll(/\$\("([^"]+)"\)/g)].map((m) => m[1]));
const missing = [...jsIds].filter((id) => !htmlIds.has(id));
assert.deepEqual(missing, [], `Missing DOM IDs in index.html: ${missing.join(", ")}`);

// 4. Validate icon & tauri.conf.json
assert.ok(iconSvg.includes("<svg"), "icon.svg must be valid SVG");
assert.equal(tauriConf.build.frontendDist, "../frontend");
assert.equal(tauriConf.app.withGlobalTauri, true);

// 5. Verify inline-edit hooks exist for plans, logs, other progress, backlog, and micro notes
for (const hook of [
  "startInlineEdit",
  "normalizeHmTime",
  "data-edit-plan",
  "data-edit-plan-log",
  "data-edit-other",
  "data-edit-backlog",
  "data-edit-micro",
]) {
  assert.ok(js.includes(hook), `Missing expected inline-edit hook in app.js: ${hook}`);
}

// 6. Verify every required Tauri icon file exists
for (const iconRel of tauriConf.bundle.icon) {
  const full = path.join(root, "src-tauri", iconRel);
  assert.ok(fs.existsSync(full), `Missing configured Tauri icon: ${iconRel}`);
}

console.log(`PASS: LightFlow Windows frontend verified (${jsIds.size} DOM bindings, CSS balanced, JS valid, inline-edit hooks present, ${tauriConf.bundle.icon.length} bundle icons present).`);
