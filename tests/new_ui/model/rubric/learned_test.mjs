// website/new/model/rubric/learned.js. Run: node tests/new_ui/model/rubric/learned_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("proposalLine: where a proposal came from, from counts and names only; the direction, and the course decision", () => {
  const edits = { kind: "edits", count: 3, label: "דף קבוצות 11", direction: "down", from: "Assignment 0" };
  assert.strictEqual(NM.proposalLine(edits), "בשאלה דף קבוצות 11 (הגשה 0) הניקוד הורד בבדיקה ב-3 עבודות");
  assert.ok(NM.proposalLine({ ...edits, direction: "up", count: 5 }).includes("הועלה בבדיקה ב-5 עבודות"));
  assert.strictEqual(NM.proposalLine({ kind: "dilemma", from: "Assignment 1", label: "דף וקטורים 3" }), "בשאלה דף וקטורים 3 (הגשה 1) הוכרע לכל הקורס");
  assert.strictEqual(NM.proposalLine({ kind: "dilemma", from: "Assignment 1" }), "בהגשה 1 הוכרע לכל הקורס");
  assert.strictEqual(NM.proposalLine({ kind: "note", from: "Assignment 6", label: "2ב", by: "דנה" }), "2ב (הגשה 6) · הערה לא טובה של המערכת · דנה");
  assert.strictEqual(NM.proposalLine({ kind: "note", from: "Assignment 6", missed: true }), "הגשה 6 · הערה שהמערכת פספסה");
  assert.ok(!/\d{4}/.test(NM.proposalLine(edits)), "no work number");
});
test("learnedMay: the admin, a manager of THIS course, and everyone when there is no permissions list; nobody else", () => {
  const f = "2026-2027/A/Linear Algebra";
  assert.strictEqual(NM.learnedMay(null, f), true);                                                    // no list on this system
  assert.strictEqual(NM.learnedMay({ role: "admin", courses: null, manages: true }, f), true);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Linear Algebra"], manages: true }, f), true);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Linear Algebra"], manages: true }, "2025-2026/B/Linear Algebra"), true);   // every semester
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Discrete Mathematics"], manages: true }, f), false);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: null, manages: true }, f), true);       // a manager of every course
  assert.strictEqual(NM.learnedMay({ role: "editor", courses: ["Linear Algebra"], manages: false, can: ["rubric"] }, f), false);
  assert.strictEqual(NM.learnedMay({ role: "viewer", courses: ["Linear Algebra"] }, f), false);
  assert.strictEqual(NM.WAITING_FOR_MANAGER, "מחכה למנהל הקורס");
});

await run();
