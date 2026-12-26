// website/new/model/rubric/skill.js. Run: node tests/new_ui/model/rubric/skill_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("skillLine: published and up to date, behind with the files, none yet, and an unreadable package", () => {
  assert.strictEqual(NM.skillLine({ names: ["grade-linear-1"], published: true, behind: {}, canPublish: true }), "סקיל הבדיקה grade-linear-1 פורסם ומעודכן");
  assert.strictEqual(NM.skillLine({ names: ["grade-linear-1"], published: true, behind: { "grade-linear-1": ["פדגוגי/Rubric.md", "Course settings.json"] }, canPublish: true }),
    "הסקיל מאחור: פדגוגי/Rubric.md, הגדרות הקורס");
  assert.ok(NM.skillLine({ names: [], published: false, behind: {}, canPublish: true }).startsWith("עוד אין סקיל"));
  assert.ok(NM.skillLine({ names: [], published: false, behind: {}, canPublish: false }).includes("מחוון שנמסר"));
  assert.strictEqual(NM.skillLine({ names: [], behind: {}, error: "boom" }), "הסקיל לא נקרא: boom");
  assert.strictEqual(NM.skillLine(null), "");
});
test("skillLine: two packages of one assignment list each changed file once", () => {
  const s = { names: ["a", "b"], published: true, behind: { a: ["x.md"], b: ["x.md", "y.md"] } };
  assert.strictEqual(NM.skillLine(s), "הסקיל מאחור: x.md, y.md");
});
test("publishNote: a first publish says it writes the standard options, a published one says it keeps its rules", () => {
  assert.ok(NM.publishNote({ published: false }).includes("אפשרויות הבדיקה הרגילות") && NM.publishNote(undefined).includes("אפשרויות הבדיקה הרגילות"));
  assert.ok(NM.publishNote({ published: false }).includes("הערות שלמות במקומן"));
  assert.ok(NM.publishNote({ published: true }).includes("בלי לשנות אותם") && !NM.publishNote({ published: true }).includes("אפשרויות הבדיקה הרגילות"));
});
test("skillFailure: a failed publish after an approval is the approval's result; a failed rebuild is the job's error; nothing while it runs", () => {
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "", result: { skill: { error: "x" } } } }), "x");
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "", result: { skill: { skill: "g", version: 1 } } } }), "");
  assert.strictEqual(NM.skillFailure({ job: { kind: "publish", running: false, error: "no points", result: null } }), "no points");
  assert.strictEqual(NM.skillFailure({ job: { kind: "publish", running: true, error: "" } }), "");
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "refused", result: null } }), "");   // the approval's own error is shown by the approve line
  assert.strictEqual(NM.skillFailure({}), "");
});
test("skillsBehindLine: one assignment or several", () => {
  assert.ok(NM.skillsBehindLine([{}]).includes("מטלה אחת") && NM.skillsBehindLine([{}, {}, {}]).includes("3 מטלות"));
});
test("publishLabel and publishAsk: a first build is 'פרסום הסקיל' with a yes about the standard options; a rebuild asks nothing", () => {
  assert.strictEqual(NM.publishLabel({ published: false }), "פרסום הסקיל");
  assert.strictEqual(NM.publishLabel({ published: true }), "לבנות שוב");
  assert.ok(NM.publishAsk({ published: false }).includes("אפשרויות הבדיקה הרגילות") && NM.publishAsk(undefined).includes("אפשרויות הבדיקה הרגילות"));
  assert.strictEqual(NM.publishAsk({ published: true }), "");
});

await run();
