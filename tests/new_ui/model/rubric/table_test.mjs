// website/new/model/rubric/table.js. Run: node tests/new_ui/model/rubric/table_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { SCREENS, run, test } from "../../page.mjs";

const tbl = () => ({ course: "x", max_grade: 100, questions: [
  { n: "קבוצות 11", points: 50, sections: [{ letter: "א", points: 50, count: 1, steps: [{ desc: "a", points: 30 }, { desc: "b", points: 20 }],
    errors: [{ desc: "e", type: "חישוב", regular: "5", strict: "6" }] }] },
  { n: "מרוכבים 6", points: 50, sections: [{ letter: "א, ב", points: 25, count: 2, steps: [{ desc: "a", points: 20 }, { desc: "b", points: 5 }], errors: [] }] }] });

test("strictOf: the regular deduction + 1, at most the section", () => {
  assert.strictEqual(NM.strictOf(2, 5), 3);
  assert.strictEqual(NM.strictOf(5, 5), 5);
  assert.strictEqual(NM.strictOf("4", 5), 5);
  assert.strictEqual(NM.strictOf(0, 5), 1);
  assert.strictEqual(NM.strictOf("עד 3", 5), null);       // a range is not made up here: the file's own strict stays
});
test("tableTotals: a question's total (sections × count) against what grading uses now", () => {
  const rows = NM.tableTotals(tbl(), { "קבוצות 11": 50, "דף מרוכבים 6": 50 });
  assert.deepStrictEqual(rows, [{ label: "קבוצות 11", total: 50, expected: 50, ok: true },
                                { label: "דף מרוכבים 6", total: 50, expected: 50, ok: true }]);
  assert.strictEqual(NM.tableTotals(tbl(), { "קבוצות 11": 50 })[0].ok, true);
  const moved = NM.tableTotals(NM.withPoints({ ...tbl(), questions: [{ ...tbl().questions[0], sections: [{ ...tbl().questions[0].sections[0], steps: [{ desc: "a", points: 25 }, { desc: "b", points: 20 }] }] }, tbl().questions[1]] }), { "קבוצות 11": 50 });
  assert.deepStrictEqual(moved[0], { label: "קבוצות 11", total: 45, expected: 50, ok: false });   // a difference shows; it is not a block
  assert.deepStrictEqual(NM.tableTotals(tbl(), {})[0], { label: "קבוצות 11", total: 50, expected: null, ok: true });
  assert.deepStrictEqual(NM.tableTotals(null, {}), []);
});
test("tableTotals: section-level labels are compared one by one, with the labels the server says a question sets", () => {
  const sec = (letter, points) => ({ letter, points, steps: [{ desc: "a", points }] });
  const r = { questions: [{ n: "9", sections: [sec("א", 6), sec("ב", 8), sec("ג", 6)] }, { n: "10", sections: [{ ...sec("א, ב", 5), count: 2 }] }] };
  const matches = [[{ label: "9א", letter: "א" }, { label: "9ב", letter: "ב" }, { label: "9ג", letter: "ג" }],
                   [{ label: "10א", letter: "א" }, { label: "10ב", letter: "ב" }]];
  const rows = NM.tableTotals(r, { "9א": 6, "9ב": 7, "9ג": 7, "10א": 5, "10ב": 5 }, matches);
  assert.deepStrictEqual(rows[0].parts.map((x) => [x.label, x.total, x.expected, x.ok]), [["9א", 6, 6, true], ["9ב", 8, 7, false], ["9ג", 6, 7, false]]);
  assert.deepStrictEqual([rows[0].label, rows[0].total, rows[0].expected, rows[0].ok], ["9", 20, 20, false]);   // the total alone would hide it
  assert.deepStrictEqual(rows[1].parts.map((x) => [x.label, x.total, x.ok]), [["10א", 5, true], ["10ב", 5, true]]);   // two letters share the section's points × count
  assert.strictEqual(rows[1].ok, true);
  assert.deepStrictEqual(NM.tableTotals(r, { "9א": 6 }, matches)[0].expected, null);                     // a label with no points now: nothing to compare
  assert.deepStrictEqual(NM.tableTotals(tbl(), { "קבוצות 11": 50 }, [[{ label: "קבוצות 11", letter: "" }], []])[0], { label: "קבוצות 11", total: 50, expected: 50, ok: true });   // question-level: as before
});
test("tableTotals: labels without the sheet's name (\"8א\", \"16\" of n \"וקטורים 8\", \"וקטורים 16\") are compared by what the server says", () => {
  const sec = (letter, points) => ({ letter, points, steps: [{ desc: "a", points }] });
  const r = { questions: [{ n: "וקטורים 8", sections: [sec("א", 6), sec("ב", 9)] }, { n: "וקטורים 16", sections: [sec("א", 4), sec("ב", 4)] }] };
  const matches = [[{ label: "8א", letter: "א" }, { label: "8ב", letter: "ב" }], [{ label: "16", letter: "" }]];   // as GET api/new/rubric/table sends them
  const points = { "8א": 7, "8ב": 8, "16": 8 };
  const rows = NM.tableTotals(r, points, matches);
  assert.deepStrictEqual(rows[0].parts.map((x) => [x.label, x.total, x.expected, x.ok]), [["8א", 6, 7, false], ["8ב", 9, 8, false]]);
  assert.deepStrictEqual([rows[0].label, rows[0].total, rows[0].expected, rows[0].ok], ["וקטורים 8", 15, 15, false]);   // the total alone would hide both
  assert.deepStrictEqual(rows[1], { label: "16", total: 8, expected: 8, ok: true });                     // question level: the label the server named
  assert.deepStrictEqual(NM.tableTotals(r, { ...points, "16": 10 }, matches)[1], { label: "16", total: 8, expected: 10, ok: false });
  assert.deepStrictEqual(NM.tableTotals(r, points)[1], { label: "וקטורים 16", total: 8, expected: null, ok: true });   // no word from the server: no guess finds "16"
  // the section is the server's letter, never a cut of the label: a label that does not end with its letter still finds it
  assert.deepStrictEqual(NM.tableTotals(r, { "Q8-1": 7 }, [[{ label: "Q8-1", letter: "א" }], []])[0].parts, [{ label: "Q8-1", total: 6, expected: 7, ok: false }]);
});
test("tableWarnings: the server's coverage lines (Ruling L1c) and the last save's warnings, each once", () => {
  const cover = ["סעיף ד של וקטורים 11 במחוון ואין לו שאלה בפרטי המטלה", "12א בפרטי המטלה ואין לו סעיף במחוון"];
  assert.deepStrictEqual(NM.tableWarnings({ coverage: cover }, null), cover);                             // before any save
  assert.deepStrictEqual(NM.tableWarnings({ coverage: cover }, { error: "", warnings: ["8א: 6 בטבלה, 7 בפרטי המטלה", cover[1]] }),
    [...cover, "8א: 6 בטבלה, 7 בפרטי המטלה"]);
  assert.deepStrictEqual(NM.tableWarnings({}, undefined), []);
  assert.deepStrictEqual(NM.tableWarnings(null, { warnings: ["x"] }), ["x"]);
  assert.ok(SCREENS.includes("NM.tableWarnings(T.data, T.msg)"));                                         // the approve screen shows them
});
test("withPoints follows the steps: section = sum of steps, question = sum of sections × count (a copy)", () => {
  const r = tbl();
  r.questions[0].sections[0].steps[0].points = 25;
  const out = NM.withPoints(r);
  assert.strictEqual(out.questions[0].sections[0].points, 45);
  assert.strictEqual(out.questions[0].points, 45);
  assert.strictEqual(out.questions[1].points, 50);            // 25 × 2
  assert.strictEqual(r.questions[0].points, 50);               // the argument is untouched
});
test("setRegular writes regular and its strict", () => {
  assert.deepStrictEqual(NM.setRegular({ desc: "e", type: "חישוב", regular: "5", strict: "6" }, "3", 20), { desc: "e", type: "חישוב", regular: "3", strict: "4" });
  assert.deepStrictEqual(NM.setRegular({ desc: "e", type: "חישוב", regular: "5", strict: "6" }, "20", 20), { desc: "e", type: "חישוב", regular: "20", strict: "20" });
  assert.deepStrictEqual(NM.setRegular({ desc: "e", regular: "5", strict: "6" }, "2-3", 20), { desc: "e", regular: "2-3", strict: "6" });
  assert.deepStrictEqual(NM.ERROR_TYPES, ["הבנה", "חוסר", "חישוב", "סימון", "נימוק חסר"]);
});

await run();
