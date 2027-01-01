// The upload window's screens, from the server's state alone (website/upload-window.js). Run by test_upload_window.py.
import assert from "node:assert";
await import("../../website/upload-window.js");
const { screenOf, view, left } = globalThis.BodekUpload;
const batch = (more = {}) => ({ zips: [{ name: "a.zip", count: 2, mb: 1 }], files: 2, grades: 3, ...more });
const scr = (s) => screenOf(s);
const text = (s) => { const v = view(s); return v.title + v.body + v.foot; };

assert.strictEqual(scr({ prep: { running: true, percent: 40 } }), "preparing");
assert.ok(text({ prep: { running: true, percent: 40, eta_s: 30 } }).includes("40%"));
assert.strictEqual(scr({ prep: { batch: batch() } }), "ready");
assert.strictEqual(scr({ prep: { batch: batch({ zips: [] }) } }), "grades");
assert.strictEqual(scr({ prep: { batch: batch({ zips: [], grades: 0 }) } }), "nothing");
assert.strictEqual(scr({ prep: { error: "x" } }), "error");
// an upload that runs wins over everything this tab had (another tab of the site started it)
assert.strictEqual(scr({ prep: { batch: batch() }, job: { running: true, by_script: true, script_state: "paste" } }), "paste");
assert.strictEqual(scr({ prep: { batch: batch() }, job: { running: true, by_script: true, script_state: "running" } }), "running");
assert.strictEqual(scr({ ended: true, job: { stopped: "needs_login" } }), "stopped");
assert.strictEqual(scr({ ended: true, job: { stopped: null } }), "done");

// zeros nobody approved are named before anything goes up, also when only grades wait
assert.ok(text({ prep: { batch: batch({ zeros: ["1013"] }) } }).includes("1013"));
assert.ok(text({ prep: { batch: batch({ zips: [], zeros: ["1013"] }) } }).includes("1013"));
assert.ok(!text({ prep: { batch: batch({ zeros: [] }) } }).includes("יקבלו 0"));

// the check against Moodle has a percent and a time
const check = { job: { running: true, phase: "verify", percent: 60, eta_s: 180 } };
assert.ok(text(check).includes("60%") && text(check).includes("3 דקות"));
assert.ok(!text({ job: { running: true, phase: "verify", percent: null } }).includes("%<"));

// what Moodle sent is text, never HTML; only a stop that can go on offers it
assert.ok(!text({ ended: true, job: { stopped: "error", message: "<img src=x>", done: 1, total: 2, batch_id: "b" } }).includes("<img"));
assert.ok(text({ ended: true, job: { stopped: "needs_login", phase: "files", batch_id: "b", total: 2 } }).includes('data-uw="resume"'));
assert.ok(!text({ ended: true, job: { stopped: "mismatch", phase: "files", batch_id: "b", total: 2 } }).includes('data-uw="resume"'));
assert.ok(text({ ended: true, job: { stopped: null, message: "ok", verify: { ok: true, complete: false } } }).includes("יש מה לבדוק"));
const ended = { stopped: null, phase: "verify", message: "ok", verify: { ok: true, complete: true } };
assert.ok(text({ ended: true, job: { ...ended, batch_id: "b" } }).includes("הכול במודל"));  // every upload ends in the check
assert.ok(text({ ended: true, job: { ...ended, grades_status: "done" } }).includes("הכול במודל"));
assert.ok(text({ ended: true, job: ended }).includes("הבדיקה מול מודל עברה"));
assert.strictEqual(left(null), "");
console.log("all passed");
