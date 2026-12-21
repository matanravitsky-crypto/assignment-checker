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
test("baseFor: only the public site reaches the local system on 8765", () => {
  assert.strictEqual(NA.baseFor(new URL("https://bodek-hacham.vercel.app/new/")), "http://127.0.0.1:8765/");
  assert.strictEqual(NA.baseFor(undefined), "/");  // no location (Node): never the system on 8765
});
test("baseFor: any other origin asks the server that served it, never 8765 (SITE_ORIGINS lets in the public site only)", () => {
  assert.strictEqual(NA.baseFor(new URL("about:srcdoc")), "/");  // a test frame
  assert.strictEqual(NA.baseFor(new URL("http://192.168.1.20:8765/new/")), "/");  // a LAN address
  assert.strictEqual(NA.baseFor(new URL("https://bodek-hacham-git-new-ui-team.vercel.app/new/")), "/");  // a Vercel preview
  assert.strictEqual(NA.baseFor(new URL("https://bodek-hacham.vercel.app.example.org/new/")), "/");
  assert.strictEqual(NA.baseFor({ hostname: "" }), "/");
});
test("pageUrl and the calls are made from BASE; no GET api/me (the name comes with the state)", () => {
  assert.strictEqual(NA.BASE, "/");  // in Node there is no location
  assert.strictEqual(NA.pageUrl({ course: "Linear Algebra", assignment: "Assignment 0", number: "0001", page: 2 }),
    "/api/page?course=Linear%20Algebra&assignment=Assignment%200&number=0001&page=2");
  assert.strictEqual(typeof NA.changes, "function");
  assert.strictEqual(typeof NA.setMe, "function");
  assert.strictEqual(NA.me, undefined);
});
test("fileUrl: a file of the shared folder as the current site links it (api/file?path=)", () => {
  assert.strictEqual(NA.fileUrl("Linear Algebra/Assignment 0/Official key/key.pdf"),
    "/api/file?path=Linear%20Algebra%2FAssignment%200%2FOfficial%20key%2Fkey.pdf");
  assert.strictEqual(typeof NA.officialKey, "function");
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

// the calls themselves, with fetch replaced: which URL and which body each one sends
async function asked(fn) {
  const seen = [], real = global.fetch;
  global.fetch = async (url, opts) => { seen.push({ url, opts }); return { ok: true, status: 200, json: async () => ({}) }; };
  try { await fn(); } finally { global.fetch = real; }
  return seen;
}
let chain = Promise.resolve();  // one at a time: they share global.fetch
const testAsync = (name, fn) => { chain = chain.then(() => fn()).then(() => console.log("ok  " + name),
  (e) => { failed++; console.log("FAIL " + name + "\n" + e.stack); }); };

testAsync("pages: ahead=1 only when asked (the current site's warm-up of the next works)", async () => {
  const o = { course: "Linear Algebra", assignment: "Assignment 0", number: "0004" };
  const [plain, ahead] = await asked(async () => { await NA.pages(o); await NA.pages({ ...o, ahead: true }); });
  assert.strictEqual(plain.url, "/api/pages?course=Linear%20Algebra&assignment=Assignment%200&number=0004");
  assert.strictEqual(ahead.url, plain.url + "&ahead=1");
  assert.strictEqual(plain.opts.cache, "no-store");
  assert.strictEqual(plain.opts.headers["X-Assignment-Checker"], "1");
});
testAsync("review posts the body as it is given", async () => {
  const body = { course: "c", assignment: "a", number: "0001", points: [1], comments: [], feedback: "", marks: [] };
  const [r] = await asked(() => NA.review(body));
  assert.strictEqual(r.url, "/api/review");
  assert.strictEqual(r.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(r.opts.body), body);
});
testAsync("a refusal carries the server's status and Hebrew error", async () => {
  const real = global.fetch;
  global.fetch = async () => ({ ok: false, status: 422, json: async () => ({ error: "העבודה השתנתה מאז שהדף נפתח" }) });
  try {
    await assert.rejects(NA.review({}), (e) => e.status === 422 && e.error === "העבודה השתנתה מאז שהדף נפתח"
      && NA.describeError(e) === "העבודה השתנתה מאז שהדף נפתח");
  } finally { global.fetch = real; }
});

testAsync("a partial save (409) carries the server's whole answer: which places were written, which failed", async () => {
  const real = global.fetch;
  global.fetch = async () => ({ ok: false, status: 409, json: async () => ({ error: "הציון לא עודכן. אפשר לשמור שוב.", updated: ["database", "notes"], failed: "grades" }) });
  try {
    await assert.rejects(NA.review({}), (e) => e.status === 409 && e.data.failed === "grades"
      && e.data.updated.join() === "database,notes" && NA.describeError(e) === "הציון לא עודכן. אפשר לשמור שוב.");
  } finally { global.fetch = real; }
});

testAsync("pull and upload: the current site's calls, with the bodies given", async () => {
  const pull = { course: "Linear Algebra", assignment: "Assignment 1", script: true };
  const prep = { course: "Linear Algebra", assignment: "Assignment 0", byScript: true };
  const start = { course: "Linear Algebra", assignment: "Assignment 0", batchId: "b1", byScript: true, dryRun: false };
  const seen = await asked(async () => {
    await NA.pullStatus(); await NA.pull(pull); await NA.pullCancel();
    await NA.uploadStatus(); await NA.uploadPrepare(prep); await NA.uploadStart(start); await NA.uploadStop();
  });
  const B = "/";
  assert.deepStrictEqual(seen.map((x) => [x.url, x.opts.method || "GET"]), [
    [B + "api/pull", "GET"], [B + "api/pull", "POST"], [B + "api/pull", "POST"],
    [B + "api/upload", "GET"], [B + "api/upload/prepare", "POST"], [B + "api/upload/start", "POST"], [B + "api/upload/stop", "POST"],
  ]);
  assert.deepStrictEqual(JSON.parse(seen[1].opts.body), pull);
  assert.deepStrictEqual(JSON.parse(seen[2].opts.body), { cancel: true });
  assert.deepStrictEqual(JSON.parse(seen[4].opts.body), prep);
  assert.deepStrictEqual(JSON.parse(seen[5].opts.body), start);
  assert.deepStrictEqual(JSON.parse(seen[6].opts.body), {});
  assert.ok(seen.every((x) => x.opts.headers["X-Assignment-Checker"] === "1" && x.opts.cache === "no-store"));
});
testAsync("claims and grading: the bodies the grading page sends", async () => {
  const seen = await asked(async () => {
    await NA.claims({ course: "Linear Algebra", assignment: "Assignment 1" });
    await NA.claim({ course: "c", assignment: "a", next: 3 });
    await NA.grade({ course: "c", assignment: "a", ids: ["0003"] });
    await NA.gradeStop({});
    await NA.gradeStatus();
  });
  const B = "/";
  assert.deepStrictEqual(seen.map((x) => [x.url, x.opts.method || "GET"]), [
    [B + "api/claims?course=Linear%20Algebra&assignment=Assignment%201", "GET"], [B + "api/claims", "POST"],
    [B + "api/grade", "POST"], [B + "api/grade/stop", "POST"], [B + "api/grade", "GET"],
  ]);
  assert.deepStrictEqual(JSON.parse(seen[1].opts.body), { course: "c", assignment: "a", next: 3 });
  assert.deepStrictEqual(JSON.parse(seen[2].opts.body), { course: "c", assignment: "a", ids: ["0003"] });
});

testAsync("task: taking over the return, the current site's body (website/app.js changeTask)", async () => {
  const body = { course: "Linear Algebra", assignment: "Assignment 0", stage: "return", take: true };
  const seen = await asked(async () => { await NA.task(body); });
  assert.deepStrictEqual(seen.map((x) => [x.url, x.opts.method]), [["/api/tasks", "POST"]]);
  assert.deepStrictEqual(JSON.parse(seen[0].opts.body), body);
});

chain.then(() => {
  if (failed) { console.log(failed + " failed"); process.exit(1); }
  console.log("all passed");
});
