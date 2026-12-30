// website/new/model/rubric/build.js. Run: node tests/new_ui/model/rubric/build_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("buildDefaultY: none below 5, 30 at most, and 11 works stay for the new grader and the samples", () => {
  assert.deepStrictEqual([NM.buildDefaultY(3), NM.buildDefaultY(40), NM.buildDefaultY(200)], [0, 29, 30]);
  assert.deepStrictEqual([NM.buildDefaultY(0), NM.buildDefaultY(4), NM.buildDefaultY(5), NM.buildDefaultY(49), NM.buildDefaultY(50)], [0, 0, 5, 30, 30]);
  assert.deepStrictEqual([NM.buildDefaultY(12), NM.buildDefaultY(20)], [5, 9]);
  assert.strictEqual(NM.buildLeftLine(30, 200), "");
  assert.strictEqual(NM.buildLeftLine(9, 20), "");
  assert.ok(NM.buildLeftLine(20, 20).includes("לא יישארו") && NM.buildLeftLine(18, 20).includes("נשארות 2 עבודות") && NM.buildLeftLine(19, 20).includes("נשארת עבודה אחת"));
  assert.strictEqual(NM.samplesSeenLine({ next: ["0001", "0002"], seen: [] }), "");
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0001", "0002"] }).startsWith("כולן שימשו גם לבנייה"));
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0002"] }).startsWith("אחת מהן שימשה גם לבנייה"));
  assert.strictEqual(NM.buildDefaultY(undefined), 0);
});
test("the cost of a build before the click, and the yes dialog that says it first", () => {
  assert.deepStrictEqual(NM.buildCost(50), { tokens: 1370000, minutes: "10–30" });
  assert.strictEqual(NM.buildCost(5).tokens, 740000);
  assert.strictEqual(NM.buildCostLine(30), "כ-1,090,000 טוקנים מהמנוי של Claude שלך, 10–30 דקות.");
  assert.ok(NM.resumeAsk(20).includes("רק את מה שלא הסתיים") && NM.resumeAsk(20).includes("פחות מבנייה שלמה (כ-950,000"));
  const ask = NM.buildAsk(30);
  assert.ok(ask.startsWith("כ-1,090,000 טוקנים מהמנוי של Claude שלך, 10–30 דקות. אפשר לצאת מהעמוד."), ask);   // the cost comes first
  assert.ok(ask.includes("30 עבודות"));
});
test("the line under a running build, by the phase of rubric/build.py", () => {
  assert.strictEqual(NM.jobLine({ phase: "committee", current: 3, total: 9 }), "הוועדה קוראת: 3 מתוך 9");
  assert.strictEqual(NM.jobLine({ phase: "prepare" }), "מכינים את דף התרגיל ואת העבודות");
  assert.strictEqual(NM.jobLine({ phase: "solutions", current: 0, total: 1 }), "כותבים את הפתרון המלא");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 1, total: 3 }), "היושב ראש מאחד את הדוחות למכוון");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 2, total: 3 }), "היושב ראש מאחד את הדוחות למכוון (ניסיון 2 מתוך 3)");
  for (const p of ["pdf", "new-grader", "draft"]) assert.ok(NM.jobLine({ phase: p }).length > 0, p);
  assert.strictEqual(NM.jobLine({ phase: "unknown", message: "משהו אחר" }), "משהו אחר");      // a phase it does not know: the server's own words
  assert.strictEqual(NM.jobLine(null), "");
});
test("how many works to build from: the chips below 50 works, and a number that is accepted", () => {
  assert.deepStrictEqual(NM.buildChips(18).map((c) => [c.y, c.label]), [[10, "10"], [18, "כולן"]]);
  assert.deepStrictEqual(NM.buildChips(40).map((c) => c.y), [10, 20, 30, 40]);
  assert.deepStrictEqual(NM.buildChips(8).map((c) => c.y), [8]);
  assert.deepStrictEqual(NM.buildChips(50), []);                                                    // from 50 on the default 30 is typed over
  assert.deepStrictEqual(NM.buildChips(3), []);                                                     // under 5 there is no build from works
  assert.strictEqual(NM.buildY("12", 18), 12);
  assert.strictEqual(NM.buildY(" 5 ", 18), 5);
  for (const bad of ["4", "19", "", "1.5", "abc", "-7", null]) assert.strictEqual(NM.buildY(bad, 18), null, String(bad));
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
