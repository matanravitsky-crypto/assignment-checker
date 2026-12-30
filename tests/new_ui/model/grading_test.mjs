// website/new/model/grading.js. Run: node tests/new_ui/model/grading_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { sub } from "./data.mjs";

test("settingsLine: the course settings in one line, as the grading reads them", () => {
  assert.strictEqual(NM.settingsLine({ level: "strict", ignore: { calc: true, copy: false }, learned: [{ text: "א" }, { text: "ב" }, { text: "ג" }], free: { text: "" } }),
    "רמה מחמירה · מתעלמים מטעויות חישוב · 3 כללים");
  assert.strictEqual(NM.settingsLine({ level: "lenient", ignore: { calc: true, copy: true }, learned: [{ text: "x" }], free: { text: "  מקבלים גם סימון אחר\n" } }),
    "רמה מקלה · מתעלמים מטעויות חישוב ומטעויות בהעתקת השאלה · כלל אחד · הגדרות במילים שלך");
  assert.strictEqual(NM.settingsLine({ level: "normal", ignore: { calc: false, copy: false }, learned: [], free: { text: "" } }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine(null), "רמה רגילה");
});
test("settingsLine: a value grading doesn't know counts as its default (grading/course_rules.text)", () => {
  assert.strictEqual(NM.settingsLine({ level: "harsh", ignore: { calc: "yes", copy: 1 }, learned: "x", free: { text: 5 } }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine({ learned: [{ text: "  " }, null, { text: "כלל" }, { at: "x" }] }), "רמה רגילה · כלל אחד");
});

const team = { subs: [
  { id: "0001", status: "graded", claim: { who: "מתן", at: "t" } },
  { id: "0002", status: "pulled", claim: { who: "מתן", at: "t" } },
  { id: "0003", status: "pulled", claim: null },
  { id: "0004", status: "pulled", claim: null },
  { id: "0005", status: "pulled", claim: { who: "יוסי", at: "t" } },
  { id: "0006", status: "graded", claim: { who: "יוסי", at: "t" } },
  { id: "0007", status: "grading", claim: { who: "מתן", at: "t" } },
  { id: "0008", status: "pulled", claim: { who: "דנה", at: "t" } },
] };

test("gradeInfo: mine, free, held by others (website/app.js info())", () => {
  const g = NM.gradeInfo(team, "מתן");
  assert.strictEqual(g.toGrade, 5);
  assert.deepStrictEqual(g.myLeft, ["0002"]);
  assert.strictEqual(g.free, 2);
  assert.strictEqual(g.canTake, 3);
  assert.strictEqual(g.heldByOthers, 2);
  assert.strictEqual(g.grading, 1);
  assert.deepStrictEqual(g.mine, { who: "מתן", all: 3, left: 1 });
  assert.deepStrictEqual(g.others, [{ who: "יוסי", all: 2, left: 1 }, { who: "דנה", all: 1, left: 1 }]);
});
test("takenBy: who took how many works, most first", () => {
  assert.deepStrictEqual(NM.takenBy(team, "מתן"), [{ who: "מתן", n: 3, mine: true }, { who: "יוסי", n: 2, mine: false }, { who: "דנה", n: 1, mine: false }]);
  assert.deepStrictEqual(NM.takenBy(team, "").map((p) => p.who), ["מתן", "יוסי", "דנה"]);
  assert.deepStrictEqual(NM.takenBy({ subs: [] }, "מתן"), []);
});
test("gradeInfo: no name, no claims", () => {
  const g = NM.gradeInfo({ subs: [{ id: "1", status: "pulled", claim: null }, { id: "2", status: "pulled", claim: { who: "x", at: "t" } }] }, "");
  assert.deepStrictEqual(g.myLeft, []);
  assert.strictEqual(g.free, 1);
  assert.strictEqual(g.canTake, 1);
  assert.deepStrictEqual(g.mine, { who: "", all: 0, left: 0 });
  assert.strictEqual(NM.gradeInfo(null, "x").toGrade, 0);
});
test("gradeCount and gradeChips (website/app.js gradePickHTML)", () => {
  assert.strictEqual(NM.gradeCount(100, 18), 18);
  assert.strictEqual(NM.gradeCount(5, 18), 5);
  assert.strictEqual(NM.gradeCount(0, 18), 1);
  assert.strictEqual(NM.gradeCount("x", 18), 1);
  assert.deepStrictEqual(NM.gradeChips(18), [18]);
  assert.deepStrictEqual(NM.gradeChips(60), [25, 50, 60]);
  assert.deepStrictEqual(NM.gradeChips(100), [25, 50, 100]);
  assert.deepStrictEqual(NM.gradeChips(0), []);
});
test("gradeBody: the body the current site sends, from its saved choices on this computer, and wholeAnswer", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  const b = NM.gradeBody(A, ["0003"], {});
  assert.deepStrictEqual(Object.keys(b), ["course", "assignment", "ids", "model", "parallel", "sendSolution", "instructions", "wholeAnswer"]);
  assert.strictEqual(b.wholeAnswer, true);
  assert.strictEqual(b.model, "claude-opus-5-5");
  assert.strictEqual(b.parallel, 5);
  assert.strictEqual(b.sendSolution, true);
  assert.strictEqual(b.instructions, NM.GRADE_INSTR);
  assert.ok(NM.GRADE_INSTR.startsWith("לבדוק כל שאלה בנפרד, לפי המכוון ולפי הפתרון הרשמי.\n"));
  const mine = NM.gradeBody(A, ["0003"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "רק זה" });
  assert.deepStrictEqual([mine.model, mine.parallel, mine.sendSolution, mine.instructions], ["claude-sonnet-5-5", 2, false, "רק זה"]);
});
test("regradable: a failed or graded work that is not approved and not being graded", () => {
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: false }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null, failed: "Claude לא ענה" }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: true }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "grading", score: 70 }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null }, "מתן"), false);
});
test("regradable: a work another grader holds only when it waits for a person (needs review or failed)", () => {
  const held = { who: "יוסי", at: "t" };
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: { who: "מתן", at: "t" } }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held, review: "לא קריא", reviewKind: "unreadable" }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null, failed: "x", reviewKind: "failed", claim: held }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held, approved: true, reviewKind: "failed" }, "מתן"), false);
});
test("regradeBody is the grade body: the same model, parallel, solution and instructions", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  assert.deepStrictEqual(NM.regradeBody(A, ["0002"], null), NM.gradeBody(A, ["0002"], null));
  assert.deepStrictEqual(NM.regradeBody(A, ["0002"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "x" }),
    NM.gradeBody(A, ["0002"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "x" }));
});
test("gradeProgress and gradeEnd (website/app.js followGrade)", () => {
  assert.deepStrictEqual(NM.gradeProgress({ running: true, done: { "0001": "graded", "0002": "failed" }, total: 8 }),
    { done: 2, total: 8, pct: 25, text: "נבדקו 2 מתוך 8…" });
  assert.strictEqual(NM.gradeProgress({ running: true, stopping: true, done: { 1: "graded" }, total: 8 }).text, "עוצר… (נבדקו 1)");
  assert.strictEqual(NM.gradeProgress({}).pct, 0);
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 3", report: { failed: {}, stopped: [] } }), { text: "הבדיקה הסתיימה: נבדקו 3", warn: false });
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 1", report: { failed: {}, stopped: ["0004"] } }), { text: "הבדיקה נעצרה: נבדקו 1", warn: true });
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 2", report: { failed: { "0003": "x" }, stopped: [] } }), { text: "הבדיקה הסתיימה: נבדקו 2", warn: true });
  assert.deepStrictEqual(NM.gradeEnd({ error: "אין מכוון", summary: "" }), { text: "אין מכוון", warn: true });
});
test("settingsLine: a level that is not a string counts as the normal one", () => {
  assert.strictEqual(NM.settingsLine({ level: ["strict"] }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine({ level: "strict" }), "רמה מחמירה");
  assert.strictEqual(NM.settingsLine({ level: "toString" }), "רמה רגילה");
});
test("gradeOff: grading waits for Claude only when the check finished and said no (website/app.js stageButton)", () => {
  assert.strictEqual(NM.gradeOff({ claude: false }, { checking: false }), true);
  assert.strictEqual(NM.gradeOff({ claude: false }, { checking: true }), false);  // still checking: the server decides
  assert.strictEqual(NM.gradeOff({ claude: false }, null), false);                // health not asked yet
  assert.strictEqual(NM.gradeOff({ claude: true }, { checking: false }), false);
  // the page was opened while the system was still starting: its state says no, and the finished check says yes
  assert.strictEqual(NM.gradeOff({ claude: false, claudeVia: null }, { checking: false, claude: true, claudeVia: "code" }), false);
  assert.strictEqual(NM.claudeVia({ claudeVia: null }, { claudeVia: "code" }), "code");
  assert.strictEqual(NM.claudeVia({ claudeVia: "api" }, null), "api");
  assert.strictEqual(NM.claudeVia(null, { claudeVia: null }), null);
  assert.strictEqual(NM.gradeOff(null, { checking: false }), false);
  assert.ok(NM.GRADE_NO_KEY.includes("claude auth login") && NM.GRADE_NO_KEY.includes("\n"));
});
test("gradeIds: my works first, then free ones at random; nothing is claimed before the server takes the run", () => {
  const sub = (id, status, who) => ({ id, status, claim: who ? { who, at: "x" } : null });
  const A = { subs: [sub("0001", "pulled", "מתן"), sub("0002", "pulled"), sub("0003", "pulled", "יוסי"), sub("0004", "pulled"),
    sub("0005", "graded"), sub("0006", "pulled"), sub("0007", "pulled", "מתן")] };
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 2, () => 0), ["0001", "0007"]);
  const three = NM.gradeIds(A, "מתן", 3, () => 0);
  assert.deepStrictEqual(three.slice(0, 2), ["0001", "0007"]);
  assert.ok(["0002", "0004", "0006"].includes(three[2]));
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 9, Math.random).sort(), ["0001", "0002", "0004", "0006", "0007"]);
  assert.ok(!NM.gradeIds(A, "מתן", 9).includes("0003"));  // someone else's: never sent
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 0), ["0001"]);  // at least one
});
test("usageLine: empty without usage, else the cost, the runs and that it is an API equivalent", () => {
  assert.strictEqual(NM.usageLine(null), "");
  assert.strictEqual(NM.usageLine({ costUsd: 12.3, runs: 120, rubric: { runs: 8, costUsd: 3.55 } }), "עלות הבדיקה עד עכשיו, בכל המטלות: $12.3 · 120 ריצות · בניית מכוונים: $3.55 · שווה ערך ל-API, לא חיוב");
  assert.strictEqual(NM.usageLine({ costUsd: 0, runs: 0, rubric: { runs: 8, costUsd: 3.55 } }), "עלות בניית המכוונים עד עכשיו: $3.55 · שווה ערך ל-API, לא חיוב");   // a rubric was built, nothing graded
  assert.strictEqual(NM.usageLine({ costUsd: 12.3, runs: 120 }), "עלות הבדיקה עד עכשיו, בכל המטלות: $12.3 · 120 ריצות · שווה ערך ל-API, לא חיוב");
});
test("gradeLeft: the time left by the pace, only after 5 works", () => {
  const job = (n, more) => ({ started_at: "2026-12-25T12:00:00", total: 20, done: Object.fromEntries(Array.from({ length: n }, (_, i) => [i, 1])), ...more });
  const at = new Date("2026-12-25T12:10:00").getTime();
  assert.strictEqual(NM.gradeLeft(job(5), at), "נשארו בערך 30 דקות");
  for (const j of [null, job(0), job(4), job(20), job(5, { stopping: true }), job(5, { started_at: "" })]) assert.strictEqual(NM.gradeLeft(j, at), "");
});

await run();
