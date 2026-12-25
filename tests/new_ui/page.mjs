// The files of the page as text, for the tests that check what is written in them (a button's name, a call that must go
// through NA, words on the screen), and a small test() that says which test failed.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
export const read = (...parts) => fs.readFileSync(path.join(ROOT, ...parts), "utf8").replace(/\r\n/g, "\n");

const PAGE_DIR = ["website", "new"];
// every .js of the page under `dir` ("" = all of it): {"screens/pull.js": its text}
export function files(dir = "") {
  const out = {};
  const walk = (rel) => {
    for (const e of fs.readdirSync(path.join(ROOT, ...PAGE_DIR, rel), { withFileTypes: true })) {
      const at = rel ? `${rel}/${e.name}` : e.name;
      if (e.isDirectory()) walk(at);
      else if (e.name.endsWith(".js")) out[at] = read(...PAGE_DIR, at);
    }
  };
  walk(dir);
  return out;
}
// what draws the page and answers its buttons: everything but the logic (model/) and the talk to the server (api.js)
export const SCREENS = ["core", "parts", "screens"].map((d) => Object.values(files(d)).join("\n")).join("\n");
export const API = read(...PAGE_DIR, "api.js");
// the text of one function or const of the screens, from its name to the end of its body
export function code(name) {
  const m = new RegExp(`^(?:export )?(?:async )?(?:function ${name}\\(|const ${name} = )`, "m").exec(SCREENS);
  if (!m) throw new Error(`${name} is not in the page's files`);
  const rest = SCREENS.slice(m.index), one = rest.split("\n")[0];
  if (/;(\s*\/\/.*)?$/.test(one) || /\}$/.test(one)) return one;
  return rest.slice(0, rest.search(/^(?:\};?|\}\);|\];)(?:\s*\/\/.*)?$/m) + 3);
}
// the text of what a click on data-act="name" does (one owner per name: core/registry.js)
export function act(name) {
  const m = new RegExp(`^(?: {4,6}|.* )(?:"${name}"|${name})(?:\\([^)]*\\) \\{|: ).*$`, "m").exec(SCREENS.replace(/data-act="[^"]*"/g, (x) => "~".repeat(x.length)));
  if (!m) throw new Error(`nobody owns data-act="${name}"`);
  if (/\},?(\s*\/\/.*)?$|\),?(\s*\/\/.*)?$/.test(m[0]) && !/\{$/.test(m[0])) return m[0];
  const rest = SCREENS.slice(m.index);
  return rest.slice(0, rest.search(/\n {4,6}\},?\n/) + 8);
}

const waiting = [];
let failed = 0;
export function test(name, fn) {
  waiting.push(async () => {
    try { await fn(); console.log("ok  " + name); } catch (e) { failed++; console.log("FAIL " + name + "\n" + e.stack); }
  });
}
export async function run() {
  for (const t of waiting) await t();
  console.log(failed ? `${failed} failed` : "all passed");
  if (failed) process.exitCode = 1;
}
