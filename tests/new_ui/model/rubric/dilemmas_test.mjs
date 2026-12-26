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
  for (const s of ["chair", "new-grader", "lint", "import", "calibration", "sample", "manual"]) assert.ok(NM.sourceLabel(s), s);
  assert.strictEqual(NM.sourceLabel("zzz"), "");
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

await run();
