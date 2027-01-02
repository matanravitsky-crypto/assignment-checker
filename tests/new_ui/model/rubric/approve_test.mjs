// website/new/model/rubric/approve.js. Run: node tests/new_ui/model/rubric/approve_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { code, run, test } from "../../page.mjs";

test("approveGates: not rendered blocks; open dilemmas and no sample works only warn", () => {
  const ok = { draft: { rendered: true }, dilemmas: { open: 0 }, samples: { count: 5 } };
  assert.deepStrictEqual(NM.approveGates(ok), []);
  assert.deepStrictEqual(NM.approveGates({ draft: { rendered: false }, dilemmas: { open: 0 }, samples: { count: 5 } }).map((g) => g.blocking), [true]);
  const warn = NM.approveGates({ draft: { rendered: true }, dilemmas: { open: 2 }, samples: { count: 0 } });
  assert.deepStrictEqual(warn.map((g) => g.blocking), [false, false]);
  assert.ok(warn[0].text.includes("2") && warn[0].text.includes("שאלות"));
  assert.ok(warn[1].text.includes("הוועדה עוד לא עברה על עבודות"));
  assert.strictEqual(NM.approveGates({ draft: { rendered: true } }).length, 1);              // the state of the later tasks is not there yet: only the samples line
  assert.strictEqual(NM.approveGates({ draft: { rendered: true }, table: { problems: ["x"] } }).filter((g) => g.blocking).length, 1);
  assert.strictEqual(NM.approveGates(null).length >= 1, true);
});
test("approveGates for an imported draft: an unmatched label blocks, a [?] left in the text only warns", () => {
  const ok = { draft: { rendered: true, kind: "imported" }, table: { kind: "imported", problems: [], unmatched: [], markdown: "# x" }, dilemmas: { open: 0 }, samples: { count: 5 } };
  assert.deepStrictEqual(NM.approveGates(ok), []);
  const bad = { ...ok, table: { ...ok.table, problems: ["שאלה 9 לא מתאימה לאף שאלה של המטלה"], unmatched: ["שאלה 9"] } };
  const gates = NM.approveGates(bad);
  assert.deepStrictEqual(gates.map((g) => g.blocking), [true]);
  assert.ok(gates[0].text.includes("שאלה 9"));
  const unsure = NM.approveGates({ ...ok, table: { ...ok.table, markdown: "| 8.1 | [?] בהיטל | −5 |" } });
  assert.deepStrictEqual(unsure.map((g) => g.blocking), [false]);
});
test("discardAsk: the yes before a discard says how many remarks its rounds handled come back open (Ruling F3)", () => {
  const two = NM.discardAsk({ rounds: [{ n: 1, remarks: ["a-1", "b-2"] }, { n: 2, remarks: ["b-2", "c-3"] }], remarks: { open: [{ id: "c-3" }], handled: 2 } });
  assert.ok(two.startsWith("לזרוק את הטיוטה?\nהשינויים שנערכו בה יאבדו, והמכוון שנמסר נשאר כמו שהוא."), two);
  assert.ok(two.includes("2 הערות שטופלו בסבבי הטיוטה יחזרו להיות פתוחות"), two);
  const one = NM.discardAsk({ rounds: [{ n: 1, remarks: ["a-1"] }], remarks: { open: [], handled: 1 } });
  assert.ok(one.includes("הערה אחת שטופלה בסבבי הטיוטה תחזור להיות פתוחה"), one);
  for (const r of [{ rounds: [], remarks: { open: [], handled: 0 } }, { rounds: [{ n: 1, remarks: ["a-1"] }], remarks: { open: [{ id: "a-1" }] } }, {}, null]) {
    const ask = NM.discardAsk(r);
    assert.ok(ask.startsWith("לזרוק את הטיוטה?") && !ask.includes("פתוח"), ask);
  }
  const run = code("rbDiscard");
  assert.ok(run.includes("confirm(NM.discardAsk(S.rb.data))"), run);
});
test("approveGates: a draft whose files are still syncing from another computer blocks with its own line (Ruling F2)", () => {
  const g = NM.approveGates({ draft: { rendered: false, syncing: true }, dilemmas: { open: 0 }, samples: { count: 5 } });
  assert.deepStrictEqual(g, [{ text: NM.SYNCING_LINE, blocking: true }]);
  assert.ok(NM.SYNCING_LINE.includes("מסתנכרנת ממחשב אחר") && NM.SYNCING_LINE.includes("לחכות"), NM.SYNCING_LINE);
  const stale = NM.approveGates({ draft: { rendered: false, syncing: false }, dilemmas: { open: 0 }, samples: { count: 5 } });
  assert.strictEqual(stale.length, 1);
  assert.ok(stale[0].blocking && stale[0].text.includes("לא נבנו מהטבלה"), stale[0].text);       // unchanged when the files are only stale
});

await run();
