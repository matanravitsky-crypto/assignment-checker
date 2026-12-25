// website/new/model/wording.js. Run: node tests/new_ui/model/wording_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

const REF_A = { rubric: [{ label: "דף קבוצות 11", points: 25 }, { label: "דף קבוצות 12", points: 25 }, { label: "דף וקטורים 3", points: 30 }] };

test("REF_FIELDS and REF_TITLES: the three fields of the report, with their Hebrew names", () => {
  assert.deepStrictEqual(NM.REF_FIELDS, ["question", "final", "solution"]);
  assert.deepStrictEqual(NM.REF_TITLES, { question: "השאלה", final: "התשובה הסופית", solution: "הפתרון" });
});
test("refRows: 'דף קבוצות 11' is matched to 'דף קבוצות  11' and an unmatched question has ref: null", () => {
  const got = { label: "דף קבוצות  11", question: "<p>הוכיחו</p>", final: [], solutions: [], edits: {} };
  const rows = NM.refRows(REF_A, [got, { label: "דף קבוצות 12", question: "x", final: [], solutions: [], edits: {} }]);
  assert.deepStrictEqual(rows.map((r) => r.label), ["דף קבוצות 11", "דף קבוצות 12", "דף וקטורים 3"]);   // one per rubric question, the rubric's order and spelling
  assert.strictEqual(rows[0].ref, got);
  assert.strictEqual(rows[1].ref.question, "x");
  assert.strictEqual(rows[2].ref, null);
  assert.deepStrictEqual(NM.refRows({ rubric: [] }, [got]), []);
  assert.deepStrictEqual(NM.refRows(null, null), []);
});
test("refField: the lecturer's wording as plain text, and the team's edit when there is one", () => {
  const ref = { question: "<p>הוכיחו ש-$A \\cap B$ &lt; 3</p>", final: ["$x=2$", "$y=3$"], solutions: ["<p>שלב א</p>", "<p>שלב ב</p>"], answer: "", outline: "",
    edits: { final: { text: "x = 5", by: "מתן", at: "2026-12-23T10:00:00" } } };
  const q = NM.refField(ref, "question");
  assert.strictEqual(q.lecturer, "הוכיחו ש-$A \\cap B$ < 3");
  assert.strictEqual(q.team, null);
  assert.strictEqual(q.text, q.lecturer);
  const f = NM.refField(ref, "final");
  assert.strictEqual(f.lecturer, "$x=2$\n$y=3$");
  assert.deepStrictEqual(f.team, { text: "x = 5", by: "מתן", at: "2026-12-23T10:00:00" });
  assert.strictEqual(f.text, "x = 5");   // what the textarea opens with
  assert.strictEqual(NM.refField(ref, "solution").lecturer, "שלב א\n\nשלב ב");
  assert.strictEqual(NM.refField({ question: "", final: [], solutions: [], answer: "<p>x=1</p>", outline: "$$a$$", edits: {} }, "final").lecturer, "x=1");   // a rubric without a sheet
  assert.strictEqual(NM.refField({ question: "", final: [], solutions: [], answer: "", outline: "$$a$$", edits: {} }, "solution").lecturer, "$$a$$");
  assert.strictEqual(NM.refField(null, "question").text, "");
});

await run();
