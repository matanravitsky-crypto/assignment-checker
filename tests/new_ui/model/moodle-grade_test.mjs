// website/new/model/moodle-grade.js. Run: node tests/new_ui/model/moodle-grade_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("moodleGrade in each mode", () => {
  const s = (moodle) => ({ moodle });
  assert.strictEqual(NM.moodleGrade(s({ mode: "grade" }), 73, 100), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: 100 }), 5, 100), 100);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: 100 }), 0, 100), 0);
  assert.strictEqual(NM.moodleGrade(s({ mode: "share" }), 73, 100), null);
  const t = s({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 100 }, { from: 30, to: 50 }] });
  assert.strictEqual(NM.moodleGrade(t, 29, 100), 0);
  assert.strictEqual(NM.moodleGrade(t, 30, 100), 50);
  assert.strictEqual(NM.moodleGrade(t, 59.9, 100), 50);
  assert.strictEqual(NM.moodleGrade(t, 95, 100), 100);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 50, to: 80 }] }), 10, 100), 10);
});
test("moodleGrade reads a bad value as course_settings.moodle_grade does", () => {
  const s = (moodle) => ({ moodle });
  // fixed without a number is "grade"; an unknown mode too; no settings at all too
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: null }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: "100" }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: true }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "harsh" }), 73), 73);
  assert.strictEqual(NM.moodleGrade(null, 73), 73);
  assert.strictEqual(NM.moodleGrade({ moodle: "x" }, 73), 73);
  // the same "from" twice: the larger "to" (the server sorts by (from, to) and takes the last)
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 60, to: 90 }, { from: 60, to: 70 }] }), 80), 90);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 60, to: 70 }, { from: 60, to: 90 }] }), 80), 90);
  // a row that is not a dict with a numeric from and to is skipped
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 50, to: "x" }, null, { from: 20, to: 30 }] }), 80), 30);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: "x" }), 80), 80);
});
test("tableRanges: the table as ranges, the way Moodle gets it", () => {
  assert.deepStrictEqual(NM.tableRanges([{ from: 60, to: 100 }, { from: 30, to: 50 }, { from: 60, to: 90 }]),
    { under: 30, rows: [{ from: 30, until: 60, to: 50 }, { from: 60, until: null, to: 100 }] });
  assert.deepStrictEqual(NM.tableRanges([{ from: 0, to: 0 }, { from: null, to: 3 }]), { under: null, rows: [{ from: 0, until: null, to: 0 }] });
  assert.deepStrictEqual(NM.tableRanges([]), { under: null, rows: [] });
  assert.deepStrictEqual(NM.tableRanges(null), { under: null, rows: [] });
});
test("moodleSamples: a few grades and what Moodle gets for each; null under share", () => {
  const s = (moodle) => ({ moodle });
  assert.deepStrictEqual(NM.moodleSamples(s({ mode: "fixed", fixed: 1 })), [{ grade: 100, moodle: 1 }, { grade: 85, moodle: 1 }, { grade: 60, moodle: 1 }, { grade: 30, moodle: 1 }, { grade: 0, moodle: 0 }]);
  assert.deepStrictEqual(NM.moodleSamples(s({ mode: "grade" })).map((x) => x.moodle), [100, 85, 60, 30, 0]);
  assert.strictEqual(NM.moodleSamples(s({ mode: "share" })), null);
});
test("gNum: a grade as the grades files write it (grades._written, f\"{x:g}\": six significant digits)", () => {
  assert.strictEqual(NM.gNum(33.333333), 33.3333);
  assert.strictEqual(NM.gNum(66.6666666), 66.6667);
  assert.strictEqual(NM.gNum(0.1 + 0.2), 0.3);
  assert.strictEqual(NM.gNum(100), 100);
  assert.strictEqual(NM.gNum(0), 0);
  assert.strictEqual(NM.gNum(null), null);
});
test("moodleSamples: what Moodle gets, written as the grades files write it", () => {
  const t = { moodle: { mode: "table", table: [{ from: 0, to: 33.333333 }] } };
  assert.deepStrictEqual(NM.moodleSamples(t).map((x) => x.moodle), [33.3333, 33.3333, 33.3333, 33.3333, 33.3333]);
});
test("moodleTry: a grade typed into the preview; one Moodle would not take does not go up (grades.to_moodle)", () => {
  const s = (moodle) => ({ moodle });
  const grade = s({ mode: "grade" }), table = s({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] });
  assert.strictEqual(NM.moodleTry(grade, "73"), 73);
  assert.strictEqual(NM.moodleTry(table, "73"), 100);
  assert.strictEqual(NM.moodleTry(table, "59.5"), 0);
  assert.strictEqual(NM.moodleTry(s({ mode: "fixed", fixed: 1 }), "0"), 0);
  for (const bad of ["120", "100.5", "-1", "", "abc", " "]) assert.strictEqual(NM.moodleTry(grade, bad), null, bad);
  assert.strictEqual(NM.moodleTry(grade, "12", 10), null);  // above the assignment's max
  assert.strictEqual(NM.moodleTry(table, "60", 50), null);  // a converted grade above the max is dropped too
  assert.strictEqual(NM.moodleTry(s({ mode: "share" }), "73"), null);
  assert.strictEqual(NM.moodleTry(s({ mode: "table", table: [{ from: 0, to: 33.333333 }] }), "50"), 33.3333);
});
test("ownMoodlePolicy: the names of the assignments the server lists in ownPolicy (GET course-settings); null without the list", () => {
  assert.deepStrictEqual(NM.ownMoodlePolicy([
    { folder: "Assignment 0 - Sets", slot: 0, title: "הגשה 0 - קבוצות ומרוכבים" },
    { folder: "Assignment 6", slot: 6, title: "הגשה 6" },
    { folder: "Extra work", slot: null, title: "עבודה נוספת - בונוס" },
    { folder: "Other", slot: null, title: "" },
    null, "x",
  ]), ["הגשה 0", "הגשה 6", "עבודה נוספת", "Other"]);
  assert.deepStrictEqual(NM.ownMoodlePolicy([]), []);
  assert.strictEqual(NM.ownMoodlePolicy(undefined), null);  // an older server: no line rather than a guess
  assert.strictEqual(NM.ownMoodlePolicy({}), null);
});

await run();
