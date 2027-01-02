// website/new/model/rubric/build.js. Run: node tests/new_ui/model/rubric/build_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("the committee builds from 5 works, or from all of them when there are fewer", () => {
  assert.deepStrictEqual([0, 3, 5, 200, undefined].map(NM.buildY), [0, 3, 5, 5, 0]);
});
test("the yes dialog says the cost first, of the build and of the first works", () => {
  const ask = NM.buildAsk(5);
  assert.ok(ask.startsWith("כ-740,000 טוקנים לבנייה") && ask.includes(`${NM.SAMPLE_COST} ב-5 העבודות הראשונות`) && ask.endsWith("להתחיל לבנות מכוון?"), ask);
  assert.ok(!NM.buildAsk(0).includes(NM.SAMPLE_COST), "no works, no cost of works");
  assert.ok(NM.resumeAsk(20).includes("רק את מה שלא הסתיים") && NM.resumeAsk(20).includes("פחות מבנייה שלמה (כ-950,000"));
});
test("a system of the version before says what it lacks: the page says it was not updated yet, and every other refusal stays as it is", () => {
  assert.ok(NM.oldBuildRefusal({ status: 409, data: { missing: ["בלי פתרון רשמי אין בנייה"] } }, 5).includes("מתעדכנת לבד"));
  assert.ok(NM.oldBuildRefusal({ status: 400, data: {} }, 3).includes("מתעדכנת לבד"));
  assert.strictEqual(NM.oldBuildRefusal({ status: 409, data: { who: "נועה" } }, 5), "");
  assert.strictEqual(NM.oldBuildRefusal({ status: 400, data: {} }, 5), "");
  assert.strictEqual(NM.oldBuildRefusal(null, 5), "");
});
test("the line under a running build, by the phase of rubric/build.py", () => {
  assert.strictEqual(NM.jobLine({ phase: "committee", current: 3, total: 9 }), "הוועדה קוראת: 3 מתוך 9");
  assert.strictEqual(NM.jobLine({ phase: "prepare" }), "מכינים את החומרים ואת העבודות");
  assert.strictEqual(NM.jobLine({ phase: "solutions", current: 0, total: 1 }), "כותבים את הפתרון המלא");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 1, total: 3 }), "היושב ראש מאחד את הדוחות למכוון");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 2, total: 3 }), "היושב ראש מאחד את הדוחות למכוון (ניסיון 2 מתוך 3)");
  for (const p of ["pdf", "new-grader", "draft"]) assert.ok(NM.jobLine({ phase: p }).length > 0, p);
  assert.strictEqual(NM.jobLine({ phase: "unknown", message: "משהו אחר" }), "משהו אחר");      // a phase it does not know: the server's own words
  assert.strictEqual(NM.jobLine(null), "");
});
test("why a build is interrupted: no job (a restart), the quota, a stop or a failure", () => {
  assert.ok(NM.interruptedWhy({ job: null }).includes("הופעל מחדש"));
  assert.ok(NM.interruptedWhy({ job: { kind: "build", running: false, limit: true, error: "נגמרה המכסה" } }).includes("המכסה"));
  const stopped = "הבנייה נעצרה. מה שהסתיים נשמר";
  assert.strictEqual(NM.interruptedWhy({ job: { kind: "build", running: false, error: stopped } }), stopped);
  assert.strictEqual(NM.interruptedWhy({ job: { kind: "build", running: false, error: "תפקיד נכשל" } }), "הבנייה נעצרה: תפקיד נכשל");
  assert.ok(NM.interruptedWhy({ job: { kind: "approve", running: false } }).includes("הופעל מחדש"));   // not a build's job
});

await run();
