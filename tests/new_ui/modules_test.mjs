// How the page is put together (the map: website/new/README.md): who may import whom, that every button has exactly one
// owner, that what is called exists, and that a file stays small enough to read. Run: node tests/new_ui/modules_test.mjs
import assert from "node:assert";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { API, ROOT, SCREENS, files, read, run, test } from "./page.mjs";

const FILES = files();
const load = (f) => import(pathToFileURL(path.join(ROOT, "website", "new", f)).href);
const code = (text) => text.replace(/^\s*\/\/.*$/gm, "");

// the parts of the page, bottom first: a file uses its own part and the parts below it
const LAYERS = ["model", "api.js", "core", "parts", "screens", "main.js"];
const layer = (f) => LAYERS.indexOf(f.split("/")[0]);
const screen = (f) => (f.startsWith("screens/") ? f.split("/")[1] : "");         // screens/review/list.js → review, screens/pull.js → pull.js
const importsOf = (f) => [...code(FILES[f]).matchAll(/^(?:import|export)\b[^;]*?\bfrom "([^"]+)";|^import "([^"]+)";/gm)]
  .map((m) => path.posix.normalize(path.posix.join(path.posix.dirname(f), m[1] || m[2])));
const GRAPH = Object.fromEntries(Object.keys(FILES).map((f) => [f, importsOf(f)]));

test("every import names a file that is here, and every file is used by the page", () => {
  for (const [f, to] of Object.entries(GRAPH)) for (const t of to) assert.ok(FILES[t] !== undefined, `${f} imports ${t}`);
  const seen = new Set();
  const visit = (f) => { if (!seen.has(f)) { seen.add(f); GRAPH[f].forEach(visit); } };
  visit("main.js");
  assert.deepStrictEqual(Object.keys(FILES).filter((f) => !seen.has(f)), [], "nobody reaches these files from main.js");
});
test("a file uses its own part and the parts below it, and a screen never another screen", () => {
  const wrong = [];
  for (const [f, to] of Object.entries(GRAPH)) {
    assert.ok(layer(f) >= 0, `${f}: a new folder needs a place in LAYERS and in the README`);
    for (const t of to) {
      if (layer(t) > layer(f)) wrong.push(`${f} → ${t} (above it)`);
      if (screen(f) && screen(t) && screen(f) !== screen(t)) wrong.push(`${f} → ${t} (another screen: what both need goes to parts/)`);
    }
  }
  assert.deepStrictEqual(wrong, []);
});
test("no two files need each other, also not through a third", () => {
  const state = {}, trail = [], cycles = [];
  const visit = (f) => {
    if (state[f] === "done") return;
    if (state[f] === "open") { cycles.push([...trail.slice(trail.indexOf(f)), f].join(" → ")); return; }
    state[f] = "open"; trail.push(f);
    GRAPH[f].forEach(visit);
    trail.pop(); state[f] = "done";
  };
  Object.keys(FILES).forEach(visit);
  assert.deepStrictEqual(cycles, []);
});
test("the logic knows no browser, and only api.js talks to the server", () => {
  for (const [f, text] of Object.entries(FILES)) {
    const c = code(text);
    if (f.startsWith("model/")) assert.ok(!/\b(document|window|localStorage|sessionStorage|location|fetch)\b[.(]/.test(c), `${f} uses the browser`);
    if (f !== "api.js") assert.ok(!/\bfetch\(/.test(c), `${f} calls the server by itself: add a function to api.js`);
  }
});
test("importing a file does nothing: all of them load here, with no browser", async () => {
  for (const f of Object.keys(FILES)) await load(f);
});
test("every button has exactly one owner, and every owner a button", async () => {
  const { PAGE } = await load("main.js");
  const registry = await load("core/registry.js");
  registry.register(...PAGE);                                // throws when a name or a route has two owners
  const owned = new Set(registry.acts());
  const drawn = new Set([...code(SCREENS).matchAll(/data-act="([a-z-]+)"/g), ...read("website", "new", "index.html").matchAll(/data-act="([a-z-]+)"/g)].map((m) => m[1]));
  assert.deepStrictEqual([...drawn].filter((a) => !owned.has(a)), [], "buttons that do nothing");
  assert.deepStrictEqual([...owned].filter((a) => !drawn.has(a)), [], "acts with no button");
  assert.ok(owned.size > 150 && registry.routes().includes("courses"));
});
test("every hook a file gives is one the registry describes, and no two files answer for the same page", async () => {
  const { PAGE } = await load("main.js");
  const told = new Set([...FILES["core/registry.js"].matchAll(/^\/\/ {3}(\w[\w, ()]*?)(?: {2,}|$)/gm)].flatMap((m) => m[1].match(/\b[a-z]\w+\b(?! *[),])|\b\w+(?=,|$| \()/gi)));
  const KNOWN = ["views", "acts", "click", "change", "input", "submit", "key", "drag", "drop", "leftField", "press", "pull", "letGo", "scrolled", "closeWindow", "cancel", "gate", "modal", "beforeDraw",
    "drawn", "frame", "reopen", "start", "loaded", "gone", "moved", "picked", "holds", "unsaved", "saving", "rubricRead"];
  for (const k of KNOWN) assert.ok(told.has(k), `core/registry.js does not describe ${k}`);
  for (const h of PAGE.flat(Infinity)) for (const k of Object.keys(h)) assert.ok(KNOWN.includes(k), `a hook nobody asks for: ${k}`);
});
test("what the screens call is there: every NM.x in model/, every NA.x in api.js, and S has every part it is asked for", async () => {
  const NM = await load("model/index.js"), { NA } = await load("api.js"), { S } = await load("core/state.js");
  const asked = (name) => [...new Set([...code(SCREENS).matchAll(new RegExp(`(?<![\\w.])${name}\\.([A-Za-z_]\\w*)`, "g"))].map((m) => m[1]))];
  assert.deepStrictEqual(asked("NM").filter((x) => !(x in NM)), []);
  assert.deepStrictEqual(asked("NA").filter((x) => !(x in NA)), []);
  assert.deepStrictEqual(asked("S").filter((x) => !(x in S)), [], "core/state.js lists everything the page remembers");
});
test("what a file gives out, someone takes", () => {
  const taken = {};
  for (const [f, text] of Object.entries(FILES)) {
    for (const m of code(text).matchAll(/^import \{([^}]*)\} from "([^"]+)";/gm)) {
      const t = path.posix.normalize(path.posix.join(path.posix.dirname(f), m[2]));
      for (const n of m[1].split(",")) if (n.trim()) (taken[t] ||= new Set()).add(n.trim().split(" as ")[0]);
    }
  }
  const idle = [], FOR_TESTS = ["core/registry.js: routes", "core/registry.js: acts"];      // this file asks for these two
  for (const [f, text] of Object.entries(FILES)) {
    if (f.startsWith("model/") || f === "main.js") continue;
    for (const m of code(text).matchAll(/^export (?:async )?(?:function|const|let) (\w+)/gm)) if (!(taken[f] && taken[f].has(m[1]))) idle.push(`${f}: ${m[1]}`);
  }
  assert.deepStrictEqual(idle.filter((x) => !FOR_TESTS.includes(x)), []);
});
test("a file says at its top what it is, and is short enough to read at once", () => {
  for (const [f, text] of Object.entries(FILES)) {
    assert.ok(/^\/\/ \S/.test(text), `${f} begins with a line that says what it is`);
    assert.ok(text.split("\n").length <= 330, `${f} is ${text.split("\n").length} lines: split it by subject`);
  }
  assert.ok(API.length > 0);
});

// ---------- "מה קורה כאן" ----------
test("every 'מה קורה כאן' a screen asks for is written, and the ones of the rubric, the details and the free text take 4 lines at most", async () => {
  const { LG } = await load("core/help-texts.js");
  const used = new Set([...SCREENS.matchAll(/lg(?:Btn|Box)\(\s*["']([\w-]+)["']/g), ...SCREENS.matchAll(/\blg:\s*["']([\w-]+)["']/g)].map((m) => m[1]));
  assert.ok(used.size > 30, "the patterns no longer match how the screens ask");
  assert.deepStrictEqual([...used].filter((k) => !LG[k]), []);
  for (const [k, [title, lines]] of Object.entries(LG)) {
    assert.ok(title && lines.length >= 1 && lines.length <= (/^rubric[A-Z]|^details$|^understand$/.test(k) ? 4 : 7), `${k}: ${lines.length} lines`);
  }
});
test("every step of the rubric has a panel and a text", async () => {
  const { LG } = await load("core/help-texts.js");
  const at = SCREENS.indexOf("const RUBRIC_PHASES = {"), table = SCREENS.slice(at, SCREENS.indexOf("\n};", at));
  assert.deepStrictEqual([...table.matchAll(/^ {2}(\w+): \{ title/gm)].map((m) => m[1]),
    ["start", "importing", "building", "interrupted", "elsewhere", "dilemmas", "samples", "approve", "publishing", "delivered", "approved"]);
  for (const m of table.matchAll(/lg: "(\w+)"/g)) assert.ok(LG[m[1]], m[1]);
});
test("what is typed and not saved is never lost: whoever has something to lose says so, before a reload and before leaving", async () => {
  const has = (hook) => Object.keys(FILES).filter((f) => new RegExp(`^ {2,4}${hook}(?::|\\()`, "m").test(FILES[f])).sort();
  assert.deepStrictEqual(has("unsaved"), ["screens/course-settings/index.js", "screens/details.js", "screens/gate.js", "screens/grade/run.js",
    "screens/pull.js", "screens/review/draft.js", "screens/review/first.js", "screens/review/upload-run.js", "screens/rubric/files.js", "screens/rubric/guidance.js",
    "screens/rubric/remarks.js", "screens/rubric/table.js", "screens/rubric/wording.js"]);
  assert.deepStrictEqual(has("holds"), ["screens/course-settings/index.js", "screens/review/draft.js", "screens/rubric/table.js"]);
  const { S } = await load("core/state.js");
  const says = async (f, key, value) => {
    const h = [(await load(f)).hooks].flat().find((x) => x.unsaved), was = S[key];
    assert.ok(!h.unsaved(), `${f}: nothing typed yet`);
    S[key] = value;
    try { assert.ok(h.unsaved(), f); } finally { S[key] = was; }
  };
  await says("screens/gate.js", "naming", true);
  await says("screens/rubric/remarks.js", "rm", { ...S.rm, text: "הערה" });
  await says("screens/review/draft.js", "work", { edit: { text: "a" } });
  await says("screens/review/first.js", "first", { x: { changed: true } });
});
test("the rubric page is drawn after every action", () => {
  // A finished action turns its busy mark off, and the server's answer may be the same as before (saving the table): rbRead
  // skips a drawing that shows nothing new, so there it must be told to draw. Otherwise every button stays off.
  const after = [...SCREENS.matchAll(/S\.rb\.(?:busy = ""|texBusy = false);\s*clearTimeout\(S\.rb\.timer\);\s*await rbRead\(([^)]*)\)/g)].map((m) => m[1]);
  assert.deepStrictEqual(after, ["A, true", "A, true"]);
});

await run();
