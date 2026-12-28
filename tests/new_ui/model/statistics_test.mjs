// website/new/model/statistics.js. Run: node tests/new_ui/model/statistics_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { sub } from "./data.mjs";

test("mean and median", () => {
  assert.strictEqual(NM.mean([80, 90, 95]), 88.3);
  assert.strictEqual(NM.median([80, 90, 95, 100]), 92.5);
  assert.strictEqual(NM.median([3, 1, 2]), 2);
  assert.strictEqual(NM.mean([]), null);
  assert.strictEqual(NM.median([]), null);
});
test("gradesOf reads numeric scores of graded subs only", () => {
  const a = { subs: [sub("1", "graded", { score: 80 }), sub("2", "returned", { score: "90" }),
    sub("3", "graded", { score: null }), sub("4", "pulled", { score: 50 }), sub("5", "graded", { score: "x" })] };
  assert.deepStrictEqual(NM.gradesOf(a), [80, 90]);
});

// an entry as GET api/stats gives it (stats/compute.py): numbers only, one per assignment of every semester
const statEntry = (course, folder, over = {}) => ({
  key: `${course}/${folder}`, course, slot: Number(folder.replace(/\D/g, "")), folder, moodle_id: "99000001", title: `מטלה ${folder}`,
  max_grade: 100, computed_at: "2026-12-20T10:00:00", computed_by: "מתן",
  counts: { submitted: 30, graded: 24, pending: 6, approved: 10, needs_review: 3, failed: 1, review_kinds: { unreadable: 3 } },
  grade: { n: 24, mean: 71.5, median: 74, sd: 12.25, min: 30, max: 100, pass_pct: 83, full_marks: 2, out_of_range: 0,
    histogram: { bins: [{ from: 0, to: 20 }, { from: 20, to: 40 }, { from: 40, to: 60 }, { from: 60, to: 80 }, { from: 80, to: 100 }], counts: [0, 2, 3, 11, 8] } },
  per_question: [
    { key: "k/q1", index: 1, label: "1", points: 50, graded: 24, mean: 40, success_pct: 80, full_marks_pct: 50, zero_pct: 0, unsure: 0,
      mistakes: [{ text: "שכחו להוכיח", count: 5, pct: 21 }, { text: "טעות חישוב", count: 9, pct: 38, in_rubric: true, deduction: 2 }] },
    { key: "k/q2", index: 2, label: "2", points: 50, graded: 24, mean: 31, success_pct: 62, full_marks_pct: 20, zero_pct: 4, unsure: 2,
      mistakes: [{ text: "חסר נימוק", count: 9, pct: 38 }] },
  ],
  graders: { count: 1, by: [{ name: "מתן", graded: 24 }] }, ...over,
});

test("statsOf: by course id and folder: the same folder in two semesters is two entries, and the viewed one wins", () => {
  const a = statEntry("2026-2027/A/Linear Algebra", "Assignment 0"), b = statEntry("2026-2027/B/Linear Algebra", "Assignment 0", { title: "שנייה" });
  const c = statEntry("2026-2027/A/Linear Algebra", "Assignment 1");
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/B/Linear Algebra", folder: "Assignment 0" }), b);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" }), a);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 1" }), c);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/C/Linear Algebra", folder: "Assignment 0" }), null);
  assert.strictEqual(NM.statsOf(null, { courseFolder: "x", folder: "y" }), null);
});
test("statsTiles: the six labels in order, and 'לבדיקה ידנית' warns when some wait", () => {
  const t = NM.statsTiles(statEntry("c", "Assignment 0"));
  assert.deepStrictEqual(t.map((x) => x.label), ["נבדקו", "ממוצע", "חציון", "עוברים", "לבדיקה ידנית", "אושרו"]);
  assert.deepStrictEqual(t.map((x) => x.value), ["24/30", "71.5", "74", "83%", "3", "10/24"]);
  assert.strictEqual(t[0].sub, "80% מההגשות");
  assert.strictEqual(t[1].sub, "מתוך 100");
  assert.strictEqual(t[2].sub, "סטיית תקן 12.25");
  assert.strictEqual(t[3].sub, "ציון 60 ומעלה");
  assert.strictEqual(t[4].sub, "1 נכשלו");
  assert.deepStrictEqual(t.map((x) => !!x.warn), [false, false, false, false, true, false]);
  const none = NM.statsTiles(statEntry("c", "Assignment 0", { counts: { submitted: 30, graded: 24, approved: 24, needs_review: 0, failed: 0 } }));
  assert.strictEqual(none[4].warn, false);
  assert.strictEqual(none[4].sub, "מקרים לאדם");
});
test("histBars: from, to, count; bins up to 60 out of 100 are low", () => {
  const b = NM.histBars(statEntry("c", "Assignment 0"));
  assert.deepStrictEqual(b, [
    { from: 0, to: 20, count: 0, low: true }, { from: 20, to: 40, count: 2, low: true }, { from: 40, to: 60, count: 3, low: true },
    { from: 60, to: 80, count: 11, low: false }, { from: 80, to: 100, count: 8, low: false }]);
  const sixty = NM.histBars(statEntry("c", "Assignment 0", { max_grade: 60 }));   // the line follows the assignment's maximum: 36, so 20-40 is not low
  assert.deepStrictEqual(sixty.map((x) => x.low), [true, false, false, false, false]);
});
test("topMistakes: by count, then question, at most n, with the questions of each kind", () => {
  const S = statEntry("c", "Assignment 0");
  assert.deepStrictEqual(NM.topMistakes(S, 15), [
    { text: "טעות חישוב", qs: [1], count: 9 }, { text: "חסר נימוק", qs: [2], count: 9 },
    { text: "שכחו להוכיח", qs: [1], count: 5 }]);
  assert.deepStrictEqual(NM.topMistakes(S, 2).map((x) => x.text), ["טעות חישוב", "חסר נימוק"]);
  assert.deepStrictEqual(NM.topMistakes({ per_question: [] }, 15), []);
});
test("topMistakes: the same wording in several questions is one row, counted in cases", () => {
  const S = { per_question: [{ index: 2, mistakes: [{ text: "כתיב", count: 4 }] }, { index: 1, mistakes: [{ text: "כתיב", count: 3 }, { text: "חישוב", count: 5 }] }] };
  assert.deepStrictEqual(NM.topMistakes(S), [{ text: "כתיב", qs: [1, 2], count: 7 }, { text: "חישוב", qs: [1], count: 5 }]);
});

await run();
