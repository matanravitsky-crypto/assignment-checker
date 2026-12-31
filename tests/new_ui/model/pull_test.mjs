// website/new/model/pull.js. Run: node tests/new_ui/model/pull_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("moodleIdTaken: a link of another assignment is told before Moodle is opened", () => {
  const list = [{ id: "a/1", moodleId: "3438638" }, { id: "a/2", moodleId: null }, { id: "b/1", moodleId: 77 }, null];
  assert.strictEqual(NM.moodleIdTaken(list, list[1], "3438638").id, "a/1");
  assert.strictEqual(NM.moodleIdTaken(list, list[1], "77").id, "b/1");
  assert.strictEqual(NM.moodleIdTaken(list, list[0], "3438638"), null);
  assert.strictEqual(NM.moodleIdTaken(list, list[1], "5"), null);
  assert.strictEqual(NM.moodleIdTaken(list, list[1], null), null);
  assert.strictEqual(NM.moodleIdTaken(undefined, null, "5"), null);
});

test("parseMoodleId: a link to the assignment, or only its number (website/app.js)", () => {
  assert.strictEqual(NM.parseMoodleId("https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=3438636&action=grading"), "3438636");
  assert.strictEqual(NM.parseMoodleId(" 3438636 "), "3438636");
  assert.strictEqual(NM.parseMoodleId("abc"), null);
  assert.strictEqual(NM.parseMoodleId(""), null);
  assert.strictEqual(NM.parseMoodleId(undefined), null);
});
test("pullBody: the bodies of POST api/pull, as the current site sends them", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  assert.deepStrictEqual(NM.pullBody(A, { script: true }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true });
  assert.deepStrictEqual(NM.pullBody(A, { byScript: true, limit: 30 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", limit: 30, byScript: true });
  assert.deepStrictEqual(NM.pullBody(A, { script: true, full: true, limit: 30 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true, full: true });
  assert.deepStrictEqual(NM.pullBody(A, { byScript: true, moodleId: "3438636" }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", moodleId: "3438636", byScript: true });
  assert.deepStrictEqual(NM.pullBody(A, { script: true, limit: 0 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true });
});
test("pullProgress: the phases of GET api/pull, in words and percent (website/app.js pullPhase, pullView)", () => {
  const paste = NM.pullProgress({ phase: "paste" });
  assert.strictEqual(paste.step, 0);
  assert.strictEqual(paste.pct, null);
  assert.strictEqual(paste.text, "מחכה שתדביקו את הסקריפט בעמוד ההגשות במודל");
  const parts = NM.pullProgress({ phase: "parts", done: 3, total: 15 });
  assert.strictEqual(parts.pct, 12);
  assert.strictEqual(parts.text, "מוריד ממודל בחלקים: 3 מתוך 15 חלקים הגיעו");
  assert.strictEqual(NM.pullProgress({ phase: "parts", done: 3, total: 0 }).text, "מוריד ממודל בחלקים: 3 חלקים הגיעו עד עכשיו");
  assert.strictEqual(NM.pullProgress({ phase: "check", done: 1, total: 2 }).pct, 65);
  assert.strictEqual(NM.pullProgress({ phase: "extract", done: 1, total: 2 }).pct, 80);
  const n = NM.pullProgress({ phase: "number", done: 10, total: 20 });
  assert.deepStrictEqual([n.step, n.pct, n.text], [3, 95, "ממספר הגשות: 10 מתוך 20"]);
  assert.strictEqual(NM.pullProgress({}).text, "מתחיל משיכה ממודל…");
  assert.strictEqual(NM.pullProgress({ phase: "parts", done: 3, total: 15, eta_s: 30 }).text,
    "מוריד ממודל בחלקים: 3 מתוך 15 חלקים הגיעו · נשארה פחות מדקה להורדה, ואחריה עוד כדקה במחשב");
  assert.strictEqual(NM.pullProgress({ phase: "number", done: 1, total: 20, eta_s: 180 }).text, "ממספר הגשות: 1 מתוך 20 · נשארו בערך 3 דקות");
});
const works = (n) => Array.from({ length: n }, (_, i) => ({ id: String(i), status: "pulled" }));
test("moodleCount: how many were pulled out of how many Moodle has", () => {
  assert.strictEqual(NM.moodleCount({ subs: works(3) }), null);                                    // a system from before the count says nothing
  assert.deepStrictEqual(NM.moodleCount({ subs: works(3), moodle: null }), { known: false, here: 3 });
  const a = { subs: works(3), moodle: { submitted: 12, waiting: 10, at: "2026-12-31T19:00:00" } };  // 9 new and one that submitted again
  assert.deepStrictEqual(NM.moodleCount(a), { known: true, here: 3, submitted: 12, waiting: 10, at: "2026-12-31T19:00:00", pct: 25 });
  assert.strictEqual(NM.moodleCount({ ...a, moodle: { ...a.moodle, waiting: null } }).waiting, 9);  // nobody said what is left: the difference
  assert.strictEqual(NM.moodleCount({ subs: [], moodle: null }, { submitted: 5, waiting: 5, at: "x" }).submitted, 5);   // a count of a moment ago
  assert.strictEqual(NM.moodleCount({ subs: works(5), moodle: { submitted: 4, waiting: 0, at: "x" } }).pct, 100);
  assert.deepStrictEqual([NM.pulledText(a), NM.pulledText({ subs: works(3) }), NM.pulledText({ subs: works(3), moodle: { submitted: 3, waiting: 1 } })], ["3 מתוך 12", "3", "3"]);
});
test("how many to pull: only choices below what waits, and never more than it", () => {
  assert.deepStrictEqual([NM.pullChips(0), NM.pullChips(60), NM.pullChips(10)], [[10, 25, 50, 100], [10, 25, 50], []]);
  assert.deepStrictEqual([NM.pullLimit(25, 60), NM.pullLimit(60, 60), NM.pullLimit(90, 60), NM.pullLimit(90, 0), NM.pullLimit(0, 60), NM.pullLimit(-3, 0)], [25, 0, 0, 90, 0, 0]);
  assert.deepStrictEqual([NM.pullGoText(25, 60), NM.pullGoText(0, 60), NM.pullGoText(25, 0), NM.pullGoText(0, 0)], ["משוך 25 מתוך 60", "משוך את כל ה-60", "משוך 25", "משוך הכול"]);
  assert.strictEqual(NM.pullBody({ courseFolder: "c", folder: "a" }, { script: true, rest: true }).rest, true);
  assert.strictEqual("rest" in NM.pullBody({ courseFolder: "c", folder: "a" }, { script: true, rest: true, full: true }), false);
});
test("countSaid: only Moodle's page with this count's token is heard", () => {
  const M = NM.MOODLE_ORIGIN, d = { bodekCount: "tok", users: 7, submitted: 5, waiting: 3 };
  assert.deepStrictEqual(NM.countSaid(d, M, null, "tok"), { users: 7, submitted: 5, waiting: 3 });
  assert.deepStrictEqual(NM.countSaid({ bodekTaking: "tok" }, M, null, "tok"), { taking: true });
  for (const [data, origin, token] of [[d, "https://evil.example", "tok"], [d, M, "other"], [d, M, undefined], [null, M, "tok"], ["x", M, "tok"],
    [{ ...d, waiting: -1 }, M, "tok"], [{ ...d, submitted: "5" }, M, "tok"], [{ bodekTaking: "x" }, M, "tok"], [{}, M, undefined]]) assert.strictEqual(NM.countSaid(data, origin, null, token), null);
  assert.strictEqual(NM.moodleOriginOf({ moodleOrigin: "http://127.0.0.1:8767" }), "http://127.0.0.1:8767");
  assert.strictEqual(NM.moodleOriginOf(null), M);
  assert.strictEqual(NM.pullProgress({ phase: "paste" }, true).text, "הלשונית של מודל מתחילה להוריד");     // no second paste
});
test("pulledBy: who pulled how many, each person once, the works that were new in their pulls", () => {
  const A = { pulls: [{ at: "2026-12-28T07:25:55", who: "ophir", mine: false, new: 200 }, { at: "2026-12-28T09:08:31", who: "ori34", mine: false, new: 468 },
    { at: "2026-12-29T09:43:54", who: "ori34", mine: false, new: 317 }, { at: "2026-12-30T00:06:00", who: "noa", mine: false, new: 0 }] };
  assert.deepStrictEqual(NM.pulledBy(A, "מתן"), [{ who: "ori34", n: 785, mine: false }, { who: "ophir", n: 200, mine: false }]);
  assert.deepStrictEqual(NM.pulledBy({ pulls: [{ who: "PC", mine: true, new: 57 }] }, "מתן"), [{ who: "מתן", n: 57, mine: true }]);
  assert.deepStrictEqual(NM.pulledBy({ pulls: [{ who: "PC", mine: true, new: 57 }] }, ""), [{ who: "PC", n: 57, mine: true }]);
  assert.deepStrictEqual(NM.pulledBy({}, "מתן"), []);                 // an older system does not send it
});
test("pullsOf: with who pulled and how many were new, also for two pulls in one minute", () => {
  const at = "2026-11-15T13:49", A = { log: [{ kind: "pull", at, text: "x" }, { kind: "pull", at, text: "x" }, { kind: "pull", at: "2026-11-02T10:00", text: "x" }],
    pulls: [{ at: `${at}:11`, who: "orkoh", mine: false, new: 96 }, { at: `${at}:28`, who: "orkoh", mine: false, new: 0 }] };
  assert.deepStrictEqual(NM.pullsOf(A, "מתן").map((l) => [l.actor, l.n]), [["orkoh", 96], ["orkoh", 0], [undefined, undefined]]);
});
test("pullsOf: the pulls of the assignment's log, newest first", () => {
  const A = { log: [{ at: "2026-12-01T10:00", kind: "pull", text: "נמשכו הגשות ממודל" }, { at: "2026-12-02T10:00", kind: "grade", text: "x" },
    { at: "2026-12-03T09:00", kind: "pull", text: "נמשכו הגשות ממודל" }] };
  assert.deepStrictEqual(NM.pullsOf(A).map((l) => l.at), ["2026-12-03T09:00", "2026-12-01T10:00"]);
  assert.deepStrictEqual(NM.pullsOf({}), []);
});
test("pullManualCmd: an empty slot's first ingest names its folders (CLAUDE.md, a new assignment)", () => {
  assert.strictEqual(NM.pullManualCmd({ moodleId: "3438636", empty: false, courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" }),
    "python -m moodle ingest 3438636");
  assert.strictEqual(NM.pullManualCmd({ moodleId: null, empty: true, courseFolder: "Linear Algebra", folder: "Assignment 2", slot: 2 }),
    'python -m moodle ingest <מזהה> --course "Linear Algebra" --name "Assignment 2"');
});

await run();
