// website/new/model/rubric/samples.js. Run: node tests/new_ui/model/rubric/samples_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("sampleRows: by number, the grade, and flagged when the grading would ask a person", () => {
  const rows = NM.sampleRows([
    { number: "0004", grade: 88, points: [40, 48], unsure: [false, false], review: "", marks: [{}, {}] },
    { number: "0011", grade: 61, points: [20, 41], unsure: [true, false], review: "", marks: [] },
    { number: "0017", grade: 70, points: [30, 40], unsure: [], review: "סעיף לא קריא", marks: [{}] },
    { number: "0020", grade: 0, points: [0, 0], unsure: [], review: "", not_graded: "עמוד אחד ארוך", marks: [] },
  ]);
  assert.deepStrictEqual(rows.map((r) => [r.number, r.grade, r.flagged]), [["0004", 88, false], ["0011", 61, true], ["0017", 70, true], ["0020", 0, true]]);
  assert.deepStrictEqual(rows.map((r) => r.notes), [2, 0, 1, 0]);
  assert.deepStrictEqual(NM.sampleRows(null), []);
  assert.deepStrictEqual(NM.sampleRows([{ grade: 5 }, null, { number: "0003" }]).map((r) => r.number), ["0003"]);   // no number, no row
});
test("samples: the cost comes first and the yes names how many works", () => {
  assert.strictEqual(NM.SAMPLE_COST, "≈ $0.6–1.1 לעבודה");
  const ask = NM.samplesAsk(5);
  assert.ok(ask.indexOf(NM.SAMPLE_COST) === 0 && ask.includes("5 עבודות") && ask.includes("?"), ask);
  assert.ok(NM.samplesAsk(1).includes("עבודה אחת"));
  assert.ok(NM.samplesAsk(3).includes("שום דבר לא נשמר"), "it says nothing is saved");
});
test("sampleMarks: a sample's marks as the work view draws them, numbered by page and from the top", () => {
  const marks = NM.sampleMarks({ marks: [{ page: 2, y0: 100, text: "b" }, { page: 1, y0: 500, text: "a2" }, { page: 1, y0: 50, text: "a1" }] });
  assert.deepStrictEqual(marks.map((x) => [x.n, x.page, x.m.text]), [[1, 1, "a1"], [2, 1, "a2"], [3, 2, "b"]]);
  assert.deepStrictEqual(NM.sampleMarks(null), []);
});

await run();
