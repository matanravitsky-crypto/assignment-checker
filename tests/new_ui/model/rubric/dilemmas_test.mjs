// website/new/model/rubric/dilemmas.js. Run: node tests/new_ui/model/rubric/dilemmas_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("dilemmaCounts, the labels and what a card's answer is", () => {
  assert.deepStrictEqual(NM.dilemmaCounts([{ decision: null }, { decision: { text: "x" } }, {}, null]), { open: 3, decided: 1 });
  assert.deepStrictEqual(NM.dilemmaCounts(undefined), { open: 0, decided: 0 });
  assert.strictEqual(NM.scopeLabel("course"), "הצעה לכל הקורס");
  assert.strictEqual(NM.scopeLabel("section"), "בסעיף");
  assert.strictEqual(NM.scopeLabel("assignment"), "בכל המטלה");
  assert.strictEqual(NM.scopeLabel("x"), "");
  for (const s of ["lint", "import", "calibration", "sample", "manual"]) assert.ok(NM.sourceLabel(s), s);
  for (const s of ["chair", "new-grader", "zzz"]) assert.strictEqual(NM.sourceLabel(s), "", s);      // Claude asks: nothing to say about it
  const sec = { section: { q: "קבוצות 11", letter: "א" }, options: ["כן", "לא"] }, free = { section: null, options: [] };
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "1" }, sec), { text: "לא", scope: "section" });
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "0", course: true }, sec), { text: "כן", scope: "course" });
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "other", other: "  אחרת  " }, free), { text: "אחרת", scope: "assignment" });
  assert.strictEqual(NM.dilemmaDecision({ pick: "other", other: "   " }, free), null);      // nothing written
  assert.strictEqual(NM.dilemmaDecision({}, sec), null);                                       // nothing picked
  assert.strictEqual(NM.dilemmaDecision({ pick: "5" }, sec), null);                            // an option that is not there
  assert.strictEqual(NM.dilemmaDecision(null, null), null);
});
test("dilemmaSeen: the work it came up in, else how many", () => {
  assert.strictEqual(NM.dilemmaSeen({ work: "0002", seen: 3 }), "עלתה בעבודה 0002");
  assert.deepStrictEqual([NM.dilemmaSeen({ seen: 1 }), NM.dilemmaSeen({ seen: 4 }), NM.dilemmaSeen({ seen: 0 }), NM.dilemmaSeen(null)], ["נראה בעבודה אחת", "נראה ב-4 עבודות", "", ""]);
});

const Q = (n, more) => Array.from({ length: n }, (_, i) => ({ id: `d${i + 1}`, source: "chair", decision: null, ...more }));
test("dilemmaBlock: ten at a time, and the next ones only when they are asked for", () => {
  const all = Q(23), first = NM.dilemmaBlock(all, [], 10);
  assert.deepStrictEqual([first.block.length, first.block[0], first.block[9], first.waiting], [10, "d1", "d10", 13]);
  for (const i of [0, 4]) all[i].decision = { text: "x" };
  assert.deepStrictEqual(NM.dilemmaBlock(all, first.block, 10), { block: ["d2", "d3", "d4", "d6", "d7", "d8", "d9", "d10"], waiting: 13 });   // an answer does not pull the next one in
  const next = NM.dilemmaBlock(all, ["d2"], 10, true);
  assert.deepStrictEqual([next.block.length, next.block.includes("d2"), next.waiting], [11, true, 10]);                                        // the unanswered ones stay with them
  assert.deepStrictEqual(NM.dilemmaBlock(Q(3), [], 10, true), { block: ["d1", "d2", "d3"], waiting: 0 });
  assert.deepStrictEqual(NM.dilemmaBlock([], ["d1"], 10), { block: [], waiting: 0 });
  assert.deepStrictEqual(NM.dilemmaBlock([...Q(12), { id: "m", source: "manual", decision: null }], ["d1"], 10).block, ["d1", "m"]);              // a question of mine is always there
});
test("dilemmaAnswers: what is picked or written and not saved yet", () => {
  const list = [{ id: "a", options: ["כן", "לא"], section: { q: "1", letter: "א" } }, { id: "b", options: [] }, { id: "c", options: ["כן", "לא"], decision: { text: "כן", scope: "assignment", default: true } }];
  assert.deepStrictEqual(NM.dilemmaAnswers(list, { a: { pick: "1" }, b: { pick: "other", other: " " }, c: { pick: "0" } }), [{ id: "a", text: "לא", scope: "section" }]);
  assert.deepStrictEqual(NM.dilemmaAnswers(list, { c: { pick: "1" }, b: { pick: "other", other: "כך" } }), [{ id: "b", text: "כך", scope: "assignment" }, { id: "c", text: "לא", scope: "assignment" }]);
  assert.deepStrictEqual([NM.dilemmaAnswers(list, {}), NM.dilemmaAnswers(null, null)], [[], []]);
});
test("hasDefault: only a question of Claude with ready answers", () => {
  assert.deepStrictEqual([{ source: "chair", options: ["x"] }, { source: "new-grader", options: ["x"] }, { source: "chair", options: [] }, { source: "manual", options: ["x"] }, null].map(NM.hasDefault), [true, true, false, false, false]);
});

await run();
