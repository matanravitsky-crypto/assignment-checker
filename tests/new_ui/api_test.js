// Node tests for website/new/api.js: the pure parts only (baseFor, describeError, mergeState); the rest is network.
const assert = require("assert");
const path = require("path");
const NA = require(path.join(__dirname, "..", "..", "website", "new", "api.js"));

let failed = 0;
function test(name, fn) {
  try { fn(); console.log("ok  " + name); } catch (e) { failed++; console.log("FAIL " + name + "\n" + e.stack); }
}
const err = (status, error, p) => Object.assign(new Error("x"), { status, error, path: p });

test("baseFor: a page the system serves asks its own server from the root, also from /new/", () => {
  assert.strictEqual(NA.baseFor(new URL("http://localhost:8765/new/")), "/");
  assert.strictEqual(NA.baseFor(new URL("http://127.0.0.1:8766/new/#courses")), "/");
  assert.strictEqual(NA.baseFor(new URL("http://localhost:8765/")), "/");
});
test("baseFor: the public site reaches the local system", () => {
  assert.strictEqual(NA.baseFor(new URL("https://bodek-hacham.vercel.app/new/")), "http://127.0.0.1:8765/");
  assert.strictEqual(NA.baseFor(undefined), "http://127.0.0.1:8765/");  // no location (Node)
});
test("pageUrl and the calls are made from BASE; no GET api/me (the name comes with the state)", () => {
  assert.strictEqual(NA.BASE, "http://127.0.0.1:8765/");  // in Node there is no location
  assert.strictEqual(NA.pageUrl({ course: "Linear Algebra", assignment: "Assignment 0", number: "0001", page: 2 }),
    "http://127.0.0.1:8765/api/page?course=Linear%20Algebra&assignment=Assignment%200&number=0001&page=2");
  assert.strictEqual(typeof NA.changes, "function");
  assert.strictEqual(typeof NA.setMe, "function");
  assert.strictEqual(NA.me, undefined);
});

test("describeError: network failure", () => {
  assert.strictEqual(NA.describeError(err(0, "", "api/state")), "המערכת במחשב הזה לא עונה");
});
test("describeError: 404 on /api/new/ means an old system", () => {
  assert.strictEqual(NA.describeError(err(404, "הכתובת לא נמצאה", "api/new/reviewed?course=a")), "צריך עדכון של המערכת במחשב הזה");
  assert.strictEqual(NA.describeError(err(404, "", "/api/new/course-settings")), "צריך עדכון של המערכת במחשב הזה");
  assert.strictEqual(NA.describeError(err(404, "הקורס לא נמצא", "api/pages")), "הקורס לא נמצא");
});
test("describeError: the server's text, or a generic one", () => {
  assert.strictEqual(NA.describeError(err(400, "חסרים קורס ומטלה", "api/review")), "חסרים קורס ומטלה");
  assert.strictEqual(NA.describeError(err(500, "", "api/review")), "משהו השתבש");
  assert.strictEqual(NA.describeError(null), "משהו השתבש");
});

test("mergeState: a stub keeps prev's assignment, a changed one is replaced, a stub with no prev is dropped", () => {
  const prev = { assignments: [{ id: "a", sig: "1", subs: [1] }, { id: "b", sig: "1", subs: [2] }] };
  const next = {
    root: "R", me: { name: "n" },
    assignments: [{ id: "a", sig: "1", same: true }, { id: "b", sig: "2", subs: [3] }, { id: "c", sig: "9", same: true }],
  };
  const m = NA.mergeState(prev, next);
  assert.deepStrictEqual(m.assignments, [{ id: "a", sig: "1", subs: [1] }, { id: "b", sig: "2", subs: [3] }]);
  assert.strictEqual(m.root, "R");
  assert.deepStrictEqual(m.me, { name: "n" });
  assert.strictEqual(next.assignments.length, 3);  // inputs untouched
});
test("mergeState: no prev", () => {
  const m = NA.mergeState(null, { assignments: [{ id: "a", same: true }, { id: "b", subs: [] }], x: 1 });
  assert.deepStrictEqual(m.assignments, [{ id: "b", subs: [] }]);
  assert.strictEqual(m.x, 1);
});
test("haveOf: sigs of what we hold", () => {
  assert.strictEqual(NA.haveOf({ assignments: [{ id: "a", sig: "s1" }, { id: "b" }, { id: "c", sig: "s3" }] }), "a:s1,c:s3");
  assert.strictEqual(NA.haveOf(null), "");
});

if (failed) { console.log(failed + " failed"); process.exit(1); }
console.log("all passed");
