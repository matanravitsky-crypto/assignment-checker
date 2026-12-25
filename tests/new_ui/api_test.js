// Node tests for website/new/api.js: the pure parts (baseFor, describeError, mergeState), the calls with fetch replaced,
// and the sign-in of website/auth.js (the session key in every call and in every address the browser asks by itself).
const assert = require("assert");
const path = require("path");
const fs = require("fs");
const API_JS = path.join(__dirname, "..", "..", "website", "new", "api.js");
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

// ---------- sign-in: website/auth.js (window.BodekAuth), loaded before api.js on the page ----------
// The real auth.js, in Node: window is the global object, and localStorage holds the session ("ac:session") or not.
const AUTH_JS = path.join(__dirname, "..", "..", "website", "auth.js");
function withAuth(session, fn) {
  const store = session ? { "ac:session": JSON.stringify(session) } : {};
  const had = { window: global.window, localStorage: global.localStorage };
  global.window = global;
  global.localStorage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: (k) => { delete store[k]; } };
  delete require.cache[require.resolve(AUTH_JS)];
  require(AUTH_JS);
  const done = () => { delete global.BodekAuth; global.window = had.window; global.localStorage = had.localStorage; };
  let out;
  try { out = fn(global.BodekAuth); } catch (e) { done(); throw e; }
  return out && out.then ? out.finally(done) : (done(), out);
}
const KEY = "k3y-Ab_c", soon = () => Date.now() / 1000 + 3600;

test("sign-in: without auth.js (Node, or an old page) the calls and the addresses are as before", () => {
  assert.strictEqual(global.BodekAuth, undefined);
  assert.ok(!NA.pageUrl({ course: "c", assignment: "a", number: "0001", page: 1 }).includes("s="));
  assert.strictEqual(NA.fileUrl("c/a/x.pdf"), "/api/file?path=c%2Fa%2Fx.pdf");
});
test("sign-in: a page image and a file carry the session key in the address (BodekAuth.withKey), as the current site's", () => {
  withAuth({ key: KEY, until: soon() }, (A) => {
    assert.ok(A && typeof A.withKey === "function");
    assert.strictEqual(NA.pageUrl({ course: "Linear Algebra", assignment: "Assignment 0", number: "0001", page: 2, v: "x1" }),
      `/api/page?course=Linear%20Algebra&assignment=Assignment%200&number=0001&page=2&v=x1&s=${KEY}`);
    assert.strictEqual(NA.fileUrl("Linear Algebra/Assignment 0/Official key/key.pdf"),
      `/api/file?path=Linear%20Algebra%2FAssignment%200%2FOfficial%20key%2Fkey.pdf&s=${KEY}`);
  });
});
test("sign-in: no session, or one that ended, adds nothing (a system with no permissions list never makes one)", () => {
  for (const session of [null, { key: KEY, until: Date.now() / 1000 - 5 }]) {
    withAuth(session, () => {
      assert.strictEqual(NA.fileUrl("c/a/x.pdf"), "/api/file?path=c%2Fa%2Fx.pdf");
      assert.ok(!NA.pageUrl({ course: "c", assignment: "a", number: "0001", page: 1 }).includes("s="));
    });
  }
});
testAsync("sign-in: every call carries the session key in its header (X-Session), GET and POST alike", async () => {
  await withAuth({ key: KEY, until: soon() }, async () => {
    const seen = await asked(async () => {
      await NA.state(); await NA.changes(); await NA.pages({ course: "c", assignment: "a", number: "0001" });
      await NA.review({}); await NA.setReviewed({}); await NA.courseSettings("c"); await NA.saveCourseSettings("c", {});
    });
    assert.strictEqual(seen.length, 7);
    assert.ok(seen.every((x) => x.opts.headers["X-Session"] === KEY && x.opts.headers["X-Assignment-Checker"] === "1"));
    assert.ok(seen.every((x) => !x.url.includes("s=")), "the key of a call is in its header, not its address");
  });
  await withAuth(null, async () => {
    const [x] = await asked(() => NA.state());
    assert.strictEqual(x.opts.headers["X-Session"], undefined);
  });
});
testAsync("sign-in: a 401 with signIn brings back the sign-in screen (BodekAuth.expired); other refusals do not", async () => {
  const real = global.fetch;
  let expired = 0;
  global.BodekAuth = { headers: () => ({ "X-Session": "old" }), withKey: (u) => u, expired: () => { expired++; } };
  try {
    global.fetch = async () => ({ ok: false, status: 401, json: async () => ({ error: "צריך להתחבר כדי להמשיך.", signIn: true }) });
    await assert.rejects(NA.state(), (e) => e.status === 401 && NA.describeError(e) === "צריך להתחבר כדי להמשיך.");
    assert.strictEqual(expired, 1);
    global.fetch = async () => ({ ok: false, status: 403, json: async () => ({ error: "אין לך הרשאה לפעולה הזו. אפשר לפנות למנהל." }) });
    await assert.rejects(NA.saveCourseSettings("c", {}), (e) => e.status === 403 && /הרשאה/.test(NA.describeError(e)));
    global.fetch = async () => ({ ok: false, status: 401, json: async () => ({ error: "x" }) });
    await assert.rejects(NA.state(), (e) => e.status === 401);
    // a damaged permissions list locks everyone: the server's own words, as the current site shows them
    global.fetch = async () => ({ ok: false, status: 503, json: async () => ({ error: "רשימת ההרשאות לא תקינה", locked: true }) });
    await assert.rejects(NA.state(), (e) => e.status === 503 && e.data.locked === true && NA.describeError(e) === "רשימת ההרשאות לא תקינה");
    assert.strictEqual(expired, 1);
  } finally { global.fetch = real; delete global.BodekAuth; }
});

// ---------- the upload script asks through this tab (PR #199): NA.scriptRelay, as website/app.js passes it on ----------
testAsync("scriptRelay: a question goes to api/upload/script/<path> as it came, with no sign-in key, and its answer as bytes", async () => {
  const real = global.fetch, seen = [];
  global.BodekAuth = { headers: () => ({ "X-Session": KEY }), withKey: (u) => u, expired: () => {} };
  try {
    global.fetch = async (url, opts) => { seen.push({ url, opts }); return { ok: true, status: 200, arrayBuffer: async () => new TextEncoder().encode('{"state":"wait"}').buffer }; };
    const got = await NA.scriptRelay("next?token=abc", false);
    assert.strictEqual(got.ok, true);
    assert.strictEqual(got.status, 200);
    assert.strictEqual(new TextDecoder().decode(got.body), '{"state":"wait"}');
    const sent = await NA.scriptRelay("result?token=abc", true, '{"name":"x"}');
    assert.strictEqual(sent.ok, true);
    const [get, post] = seen;
    assert.strictEqual(get.url, "/api/upload/script/next?token=abc");
    assert.deepStrictEqual(get.opts, { method: "GET", cache: "no-store" });  // no headers at all: no X-Session, as the current site
    assert.strictEqual(post.url, "/api/upload/script/result?token=abc");
    assert.deepStrictEqual(post.opts, { method: "POST", cache: "no-store", body: '{"name":"x"}', headers: { "Content-Type": "text/plain" } });
    global.fetch = async () => ({ ok: false, status: 403, arrayBuffer: async () => new ArrayBuffer(0) });
    const refused = await NA.scriptRelay("next?token=bad", false);
    assert.deepStrictEqual([refused.ok, refused.status], [false, 403]);
    global.fetch = async () => { throw new TypeError("Failed to fetch"); };
    assert.deepStrictEqual(await NA.scriptRelay("next?token=abc", false), { ok: false, status: 0 });  // the script asks again
  } finally { global.fetch = real; delete global.BodekAuth; }
});
testAsync("grades only: how many wait (GET api/grades) and the start after the yes, with the current site's bodies", async () => {
  await withAuth({ key: KEY, until: soon() }, async () => {
    const [g, start] = await asked(async () => {
      await NA.grades("Linear Algebra", "Assignment 0");
      await NA.gradesStart({ course: "Linear Algebra", assignment: "Assignment 0", byScript: true });
    });
    assert.strictEqual(g.url, "/api/grades?course=Linear%20Algebra&assignment=Assignment%200");
    assert.strictEqual(start.url, "/api/grades/start");
    assert.deepStrictEqual(JSON.parse(start.opts.body), { course: "Linear Algebra", assignment: "Assignment 0", byScript: true });
    assert.ok([g, start].every((x) => x.opts.headers["X-Session"] === KEY));
  });
});

testAsync("verifyStart: POST api/upload/verify/start with the course and the assignment only", async () => {
  await withAuth({ key: KEY, until: soon() }, async () => {
    const [v] = await asked(async () => {
      await NA.verifyStart({ courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0", title: "x", moodleId: "1" });
    });
    assert.strictEqual(v.url, "/api/upload/verify/start");
    assert.strictEqual(v.opts.method, "POST");
    assert.deepStrictEqual(JSON.parse(v.opts.body), { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 0" });
    assert.strictEqual(v.opts.headers["X-Session"], KEY);
  });
});

testAsync("readiness: GET api/ready for the assignment, install and sign-in by POST; never the Chrome check", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  const seen = await asked(async () => { await NA.ready(A); await NA.claudeInstall(); await NA.claudeLogin(true); await NA.claudeLogin(false); });
  assert.strictEqual(seen[0].url, "/api/ready?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%200");
  assert.strictEqual(seen[0].opts.method || "GET", "GET");
  assert.strictEqual(seen[1].url, "/api/claude/install");
  assert.strictEqual(seen[1].opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(seen[1].opts.body), {});
  assert.strictEqual(seen[2].url, "/api/claude/login");
  assert.strictEqual(seen[2].opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(seen[2].opts.body), { restart: true });
  assert.deepStrictEqual(JSON.parse(seen[3].opts.body), { restart: false });
  assert.ok(!fs.readFileSync(API_JS, "utf8").includes("ready/check"));
});

const NEW_API_CALLS = [[NA.regrade, { course: "c", assignment: "a", ids: ["0001"] }], [NA.regradeQueue, { courseFolder: "c", folder: "a" }],
  [NA.details, { courseFolder: "c", folder: "a" }], [NA.saveDetails, { course: "c", assignment: "a", maxGrade: 90 }],
  [NA.material, { courseFolder: "c", folder: "a" }], [NA.uploadMaterial, { course: "c", assignment: "a", kind: "sheet" }],
  [NA.rubric, { courseFolder: "c", folder: "a" }], [NA.rubricBuild, { courseFolder: "c", folder: "a" }], [NA.rubricStop, { courseFolder: "c", folder: "a" }], [NA.tex], [NA.texCheck], [NA.texInstall],
  [NA.samples, { courseFolder: "c", folder: "a" }], [NA.rubricSamples, { courseFolder: "c", folder: "a" }]];
testAsync("regrade: POST api/new/regrade with the body as given; the queue by GET with the course and the assignment", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  const body = { course: A.courseFolder, assignment: A.folder, ids: ["0002"], model: "claude-opus-5-5", parallel: 5, sendSolution: true, instructions: "x" };
  const [post, get] = await asked(async () => { await NA.regrade(body); await NA.regradeQueue(A); });
  assert.strictEqual(post.url, "/api/new/regrade");
  assert.strictEqual(post.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(post.opts.body), body);
  assert.strictEqual(get.url, "/api/new/regrade?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%200");
  assert.strictEqual(get.opts.method || "GET", "GET");
});
testAsync("copying: POST api/copying with the course and the assignment; the status by GET api/copying", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  const [post, get] = await asked(async () => { await NA.copyingStart(A); await NA.copyingStatus(); });
  assert.strictEqual(post.url, "/api/copying");
  assert.strictEqual(post.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(post.opts.body), { course: A.courseFolder, assignment: A.folder });
  assert.strictEqual(get.url, "/api/copying");
  assert.strictEqual(get.opts.method || "GET", "GET");
});
testAsync("sync, open the folder, integrity: the four paths and their bodies", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  const [refresh, open, integrity, dry, fix] = await asked(async () => {
    await NA.refresh(); await NA.openFolder(A, "upload"); await NA.integrity(); await NA.integrityFix(A, true); await NA.integrityFix(A, false);
  });
  assert.strictEqual(refresh.url, "/api/refresh");
  assert.strictEqual(refresh.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(refresh.opts.body), {});
  assert.strictEqual(open.url, "/api/open");
  assert.strictEqual(open.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(open.opts.body), { course: A.courseFolder, assignment: A.folder, which: "upload" });
  assert.strictEqual(integrity.url, "/api/integrity");
  assert.strictEqual(integrity.opts.method || "GET", "GET");
  assert.strictEqual(dry.url, "/api/integrity/fix");
  assert.strictEqual(dry.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(dry.opts.body), { course: A.courseFolder, assignment: A.folder, dryRun: true });  // a dry run says what would change
  assert.deepStrictEqual(JSON.parse(fix.opts.body), { course: A.courseFolder, assignment: A.folder, dryRun: false });
});
testAsync("add: the options by GET api/course/options; the new course or assignments by POST api/course with the body as given", async () => {
  const body = { year: "2026-2027", semester: "A", name: "Calculus 1", title: "חדוא 1", count: 3, start: 1 };
  const [get, post] = await asked(async () => { await NA.courseOptions(); await NA.addCourse(body); });
  assert.strictEqual(get.url, "/api/course/options");
  assert.strictEqual(get.opts.method || "GET", "GET");
  assert.strictEqual(post.url, "/api/course");
  assert.strictEqual(post.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(post.opts.body), body);
});
testAsync("new /api/new routes: 404 says the system needs an update", async () => {
  const real = global.fetch;
  global.fetch = async () => ({ ok: false, status: 404, json: async () => ({}) });
  try {
    for (const [fn, arg] of NEW_API_CALLS) {
      let caught = null;
      try { await fn(arg); } catch (e) { caught = e; }
      assert.ok(caught, "the call fails on 404");
      assert.strictEqual(NA.describeError(caught), "צריך עדכון של המערכת במחשב הזה");
    }
  } finally { global.fetch = real; }
});

testAsync("stats: GET api/stats; reportCtx: the course and assignment of A, and api(path) is a GET that resolves to the parsed answer", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0", title: "קבוצות" };
  const seen = await asked(async () => { await NA.stats(); });
  assert.strictEqual(seen[0].url, "/api/stats");
  assert.strictEqual(seen[0].opts.method || "GET", "GET");
  const ctx = NA.reportCtx(A);
  assert.strictEqual(ctx.course, A.courseFolder);
  assert.strictEqual(ctx.assignment, "Assignment 0");
  assert.strictEqual(ctx.title, "קבוצות");
  assert.strictEqual(ctx.base, NA.BASE);   // report.js posts to ctx.base + path itself
  const real = global.fetch, urls = [];
  global.fetch = async (url, opts) => { urls.push({ url, opts }); return { ok: true, status: 200, json: async () => ({ ready: true, questions: [{ name: "1" }] }) }; };
  try {
    const got = await ctx.api("api/report?x");
    assert.deepStrictEqual(got, { ready: true, questions: [{ name: "1" }] });   // parsed, as the current site's api() gives report.js
    assert.strictEqual(urls[0].url, "/api/report?x");
    assert.strictEqual(urls[0].opts.method || "GET", "GET");
    assert.strictEqual(urls[0].opts.headers["X-Assignment-Checker"], "1");
  } finally { global.fetch = real; }
});
testAsync("reference: GET asks by course and assignment, saveReference posts label, field and text ('' restores the lecturer's)", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0 - Sets and Complex Numbers" };
  const seen = await asked(async () => { await NA.reference(A); await NA.saveReference(A, "דף קבוצות 11", "final", "x = 5"); await NA.saveReference(A, "דף קבוצות 11", "final", ""); });
  assert.deepStrictEqual(seen.map((x) => [x.url, x.opts.method || "GET"]), [
    ["/api/reference?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%200%20-%20Sets%20and%20Complex%20Numbers", "GET"],
    ["/api/reference", "POST"], ["/api/reference", "POST"]]);
  assert.deepStrictEqual(JSON.parse(seen[1].opts.body), { course: A.courseFolder, assignment: A.folder, label: "דף קבוצות 11", field: "final", text: "x = 5" });
  assert.deepStrictEqual(JSON.parse(seen[2].opts.body), { course: A.courseFolder, assignment: A.folder, label: "דף קבוצות 11", field: "final", text: "" });
});
testAsync("understand: POST api/new/course-settings/understand with the course and the text, nothing else", async () => {
  const [one] = await asked(async () => { await NA.understand("2026-2027/A/Linear Algebra", "לא לתת ציון, רק הערות."); });
  assert.strictEqual(one.url, "/api/new/course-settings/understand");
  assert.strictEqual(one.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(one.opts.body), { course: "2026-2027/A/Linear Algebra", text: "לא לתת ציון, רק הערות." });
  const real = global.fetch;
  global.fetch = async () => ({ ok: false, status: 422, json: async () => ({ error: "שרת בדיקה: אין כאן Claude." }) });
  try {
    await assert.rejects(NA.understand("c", "x"), (e) => e.status === 422 && NA.describeError(e) === "שרת בדיקה: אין כאן Claude.");
  } finally { global.fetch = real; }
});
testAsync("rubric: GET api/new/rubric with the course and the assignment, and nothing else", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const [r] = await asked(async () => { await NA.rubric(A); });
  assert.strictEqual(r.url, "/api/new/rubric?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%202");
  assert.strictEqual(r.opts.method || "GET", "GET");
  assert.strictEqual(r.opts.body, undefined);
});
testAsync("rubric build: POST api/new/rubric/build with y and the yes, POST api/new/rubric/stop with the assignment only", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const [b, s] = await asked(async () => { await NA.rubricBuild(A, 30); await NA.rubricStop(A); });
  assert.strictEqual(b.url, "/api/new/rubric/build");
  assert.strictEqual(b.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(b.opts.body), { course: A.courseFolder, assignment: A.folder, y: 30, confirm: true });
  assert.strictEqual(s.url, "/api/new/rubric/stop");
  assert.strictEqual(s.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(s.opts.body), { course: A.courseFolder, assignment: A.folder });
});
testAsync("samples: GET api/new/rubric/samples with the course and the assignment; the run POSTs the yes, and the numbers only when given", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const [g, p, q] = await asked(async () => { await NA.samples(A); await NA.rubricSamples(A); await NA.rubricSamples(A, ["0004", "0011"]); });
  assert.strictEqual(g.url, "/api/new/rubric/samples?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%202");
  assert.strictEqual(g.opts.method || "GET", "GET");
  assert.strictEqual(p.url, "/api/new/rubric/samples");
  assert.strictEqual(p.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(p.opts.body), { course: A.courseFolder, assignment: A.folder, confirm: true });
  assert.deepStrictEqual(JSON.parse(q.opts.body), { course: A.courseFolder, assignment: A.folder, confirm: true, numbers: ["0004", "0011"] });
});
testAsync("calibrate: POST api/new/rubric/calibrate always carries the person's yes, with the course and the assignment", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const [p] = await asked(async () => { await NA.rubricCalibrate(A); });
  assert.strictEqual(p.url, "/api/new/rubric/calibrate");
  assert.strictEqual(p.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(p.opts.body), { course: A.courseFolder, assignment: A.folder, confirm: true });
});
testAsync("learned: GET api/new/rubric/learned by the course alone; accept carries the wording, dismiss only the id", async () => {
  const f = "2026-2027/A/Linear Algebra";
  const [g, a, d] = await asked(async () => {
    await NA.learned(f); await NA.learnedAct(f, "dilemma:Assignment 1:d5", "accept", "לא מורידים על סימון"); await NA.learnedAct(f, "dilemma:Assignment 1:d5", "dismiss", "ignored");
  });
  assert.strictEqual(g.url, "/api/new/rubric/learned?course=2026-2027%2FA%2FLinear%20Algebra");
  assert.strictEqual(g.opts.method === undefined || g.opts.method === "GET", true);
  assert.strictEqual(a.url, "/api/new/rubric/learned");
  assert.deepStrictEqual(JSON.parse(a.opts.body), { course: f, id: "dilemma:Assignment 1:d5", action: "accept", text: "לא מורידים על סימון" });
  assert.deepStrictEqual(JSON.parse(d.opts.body), { course: f, id: "dilemma:Assignment 1:d5", action: "dismiss" });
  assert.ok(!("assignment" in JSON.parse(a.opts.body)), "a course's route never names an assignment");
});
testAsync("publish: POST api/new/rubric/publish with the course and the assignment and nothing else", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const [p] = await asked(async () => { await NA.publish(A); });
  assert.strictEqual(p.url, "/api/new/rubric/publish");
  assert.strictEqual(p.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(p.opts.body), { course: A.courseFolder, assignment: A.folder });
});
testAsync("tex: GET api/new/tex; the check POSTs {}; the install POSTs the yes and nothing else", async () => {
  const [t, c, i] = await asked(async () => { await NA.tex(); await NA.texCheck(); await NA.texInstall(); });
  assert.strictEqual(t.url, "/api/new/tex");
  assert.strictEqual(t.opts.method || "GET", "GET");
  assert.strictEqual(c.url, "/api/new/tex/check");
  assert.strictEqual(c.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(c.opts.body), {});
  assert.strictEqual(i.url, "/api/new/tex/install");
  assert.strictEqual(i.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(i.opts.body), { yes: true });
});
testAsync("details and material: GET with the course and the assignment, POST with the body as given", async () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 2" };
  const body = { course: A.courseFolder, assignment: A.folder, maxGrade: 90, points: [45, 45], ack: 3, sumAck: true };
  const up = { course: A.courseFolder, assignment: A.folder, kind: "solution", fileName: "s.pdf", data: "JVBERi0=", pages: [1, 2] };
  const [d, sd, m, um] = await asked(async () => { await NA.details(A); await NA.saveDetails(body); await NA.material(A); await NA.uploadMaterial(up); });
  const q = "?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%202";
  assert.strictEqual(d.url, "/api/new/details" + q);
  assert.strictEqual(d.opts.method || "GET", "GET");
  assert.strictEqual(sd.url, "/api/new/details");
  assert.strictEqual(sd.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(sd.opts.body), body);
  assert.strictEqual(m.url, "/api/new/material" + q);
  assert.strictEqual(m.opts.method || "GET", "GET");
  assert.strictEqual(um.url, "/api/new/material");
  assert.strictEqual(um.opts.method, "POST");
  assert.deepStrictEqual(JSON.parse(um.opts.body), up);
});
chain.then(() => {
  if (failed) { console.log(failed + " failed"); process.exit(1); }
  console.log("all passed");
});
