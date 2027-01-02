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
test("a round of works: the button, and the yes with the cost first", () => {
  assert.strictEqual(NM.SAMPLE_COST, "≈ $0.6–1.1 לעבודה");
  assert.strictEqual(NM.roundLabel(false, 5, 0), "לעבור על 5 עבודות");
  assert.strictEqual(NM.roundLabel(true, 5, 0), "לעבור על עוד 5 עבודות");
  assert.strictEqual(NM.roundLabel(true, 5, 3), "לשלוח את 3 ההערות ולעבור על עוד 5 עבודות");
  assert.strictEqual(NM.roundLabel(true, 1, 1), "לשלוח את ההערה ולעבור על עבודה אחת");
  const ask = NM.samplesAsk(5), more = NM.samplesAsk(5, 2);
  assert.ok(ask.indexOf(NM.SAMPLE_COST) === 0 && ask.includes("5 עבודות") && ask.includes("שום ציון לא נכתב"), ask);
  assert.ok(NM.samplesAsk(1).includes("עבודה אחת") && more.includes("לשלוח לוועדה את 2 ההערות, ואז לבדוק 5 עבודות"), more);
});
test("roundChanges: what a round put in the draft, what did not fit, and what the committee asks", () => {
  const add = (desc) => ({ q: "11", letter: "א", action: "add", desc, type: "חישוב", regular: "2" });
  const c = NM.roundChanges({ n: 2, patches: [add("אחת"), add("שתיים")], accepted: [1], questions: ["למה?"] });
  assert.ok(c.n === 2 && c.done.length === 1 && c.done[0].includes("שתיים") && c.left.length === 1 && c.left[0].includes("אחת"));
  assert.deepStrictEqual(c.asks, ["למה?"]);
  assert.strictEqual(NM.roundChanges(undefined), null);
});
test("samplesSeenLine: works that the build read too, and works that were in a round already", () => {
  assert.strictEqual(NM.samplesSeenLine({ next: ["0001", "0002"], seen: [] }), "");
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0001", "0002"] }).startsWith("כולן שימשו גם לבנייה"));
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0002"] }).startsWith("אחת מהן שימשה גם לבנייה"));
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0002"], again: ["0001", "0002"] }).startsWith("כל העבודות כבר היו בסבב"));
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], again: ["0001"] }).startsWith("אחת מהן כבר הייתה בסבב"));
});
test("sampleMarks: a sample's marks as the work view draws them, numbered by page and from the top", () => {
  const marks = NM.sampleMarks({ marks: [{ page: 2, y0: 100, text: "b" }, { page: 1, y0: 500, text: "a2" }, { page: 1, y0: 50, text: "a1" }] });
  assert.deepStrictEqual(marks.map((x) => [x.n, x.page, x.m.text]), [[1, 1, "a1"], [2, 1, "a2"], [3, 2, "b"]]);
  assert.deepStrictEqual(NM.sampleMarks(null), []);
});

await run();
