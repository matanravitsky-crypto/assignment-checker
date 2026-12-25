// website/new/model/copying.js. Run: node tests/new_ui/model/copying_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

const A0 = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0 - Sets and Complex Numbers" };
// the shape of actions.copying_state: what GET api/state gives an assignment as `copying`
const rep = { checkedAt: "2026-12-23T10:00:00", by: "מתן (PC)", summary: "נבדקו 24 הגשות: 1 זוגות חשודים, מהם 1 חשד חזק.", checked: 24, repeated: [],
  stale: false, pairs: [{ a: "0011", b: "0012", level: "strong", reasons: [{ kind: "file", pages: [] }, { kind: "page", pages: [[1, 1, 0], [2, 2, 0]] }] }] };

test("copyingView: never ran, running, stale, done; the policy warning", () => {
  assert.strictEqual(NM.copyingView({ copying: null }, null).state, "never");
  assert.strictEqual(NM.copyingView(A0, { running: true, course: A0.courseFolder, assignment: A0.folder, done: 3, total: 24 }).state, "running");
  assert.strictEqual(NM.copyingView({ copying: { ...rep, stale: true } }, null).state, "stale");
  const v = NM.copyingView({ copying: rep }, null);
  assert.strictEqual(v.state, "done");
  assert.deepStrictEqual(v.pairs.map((p) => [p.a, p.b, p.strong]), [["0011", "0012", true]]);
  assert.strictEqual(NM.copyingView({ coursePolicy: { perQuestion: "any" }, copying: null }, null).warnPolicy, true);
  assert.strictEqual(NM.copyingView({ coursePolicy: null, copying: null }, null).warnPolicy, false);
});
test("copyingView: the texts say what the person needs, and the warning goes only when the check is fresh", () => {
  const run = { running: true, course: A0.courseFolder, assignment: A0.folder, done: 3, total: 24 };
  assert.strictEqual(NM.copyingView({ ...A0, copying: null }, run).text, "נבדקו 3 מתוך 24…");
  assert.strictEqual(NM.copyingView({ copying: null }, null).text, "בדיקת ההעתקות עוד לא רצה במטלה הזו.");
  assert.strictEqual(NM.copyingView({ copying: rep }, null).text, rep.summary);
  assert.strictEqual(NM.copyingView({ copying: { ...rep, stale: true } }, null).text, "הגיעו הגשות או שינויים מאז הבדיקה האחרונה: " + rep.summary);
  const policy = { perQuestion: "any" };
  assert.strictEqual(NM.copyingView({ coursePolicy: policy, copying: { ...rep, stale: true } }, null).warnPolicy, true);
  assert.strictEqual(NM.copyingView({ coursePolicy: policy, copying: rep }, null).warnPolicy, false);
  assert.strictEqual(NM.copyingView({ coursePolicy: null, copying: { ...rep, stale: true } }, null).warnPolicy, false);
});
test("copyingView: a job of another assignment is not this one's; strong pairs come first, each with its reasons in words", () => {
  const other = { running: true, course: A0.courseFolder, assignment: "Assignment 1 - Vectors", done: 1, total: 2 };
  assert.strictEqual(NM.copyingView({ ...A0, copying: null }, other).state, "never");
  const weak = { a: "0001", b: "0002", level: "weak", reasons: [{ kind: "author", pages: [] }] };
  const v = NM.copyingView({ copying: { ...rep, pairs: [weak, rep.pairs[0]] } }, null);
  assert.deepStrictEqual(v.pairs.map((p) => [p.a, p.b, p.strong]), [["0011", "0012", true], ["0001", "0002", false]]);
  assert.strictEqual(v.pairs[0].why, NM.COPY_KIND.file + ", " + NM.COPY_KIND.page);
  assert.strictEqual(v.pairs[1].why, "אותו מחבר במטא-דאטה של ה-PDF");
});
test("COPY_KIND: the words of copying/check.py KIND_TEXT, for the same kinds", () => {
  assert.deepStrictEqual(Object.keys(NM.COPY_KIND), ["file", "doc_id", "author", "created", "page", "text"]);
  assert.strictEqual(NM.COPY_KIND.file, "אותו קובץ בדיוק");
});

await run();
