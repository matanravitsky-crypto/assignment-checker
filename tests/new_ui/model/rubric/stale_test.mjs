// website/new/model/rubric/stale.js. Run: node tests/new_ui/model/rubric/stale_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("staleIds: mine and free works only, the unknown ones only when asked", () => {
  const s = { older: ["0003", "0004"], unknown: ["0005"], mine: ["0003", "0005"], free: [], others: { "יוסי": 1 } };
  assert.deepStrictEqual(NM.staleIds(s, false), ["0003"]);
  assert.deepStrictEqual(NM.staleIds(s, true), ["0003", "0005"]);
  const t = { older: ["0007", "0003", "0009"], unknown: ["0005"], mine: ["0003"], free: ["0009", "0005", "0007"] };
  assert.deepStrictEqual(NM.staleIds(t, false), ["0003", "0007", "0009"], "sorted, free and mine together");
  assert.deepStrictEqual(NM.staleIds(t, true), ["0003", "0005", "0007", "0009"]);
  assert.deepStrictEqual(NM.staleIds(null, true), []);
  assert.deepStrictEqual(NM.staleIds({ older: [], unknown: [], mine: [], free: [] }, true), []);
});
test("staleLine: how many unapproved works were graded by an older rubric, and who holds the rest", () => {
  const s = { older: ["0003", "0004"], unknown: ["0005"], mine: ["0003"], free: ["0005"], others: { "יוסי": 1 }, approved: 2 };
  const line = NM.staleLine(s, 0.5);
  assert.ok(line.includes("2 עבודות לא מאושרות נבדקו במחוון קודם"), line);
  assert.ok(line.includes("עבודה אחת אצל יוסי"), "a holder is named with the count: " + line);
  assert.ok(NM.staleLine({ older: ["0003", "0004", "0006", "0007"], others: { "יוסי": 3 } }, 0.5).includes("3 עבודות אצל יוסי"));
  assert.strictEqual(NM.staleLine({ older: ["0003"], unknown: [], mine: ["0003"], free: [], others: {} }, null),
    "עבודה אחת לא מאושרת נבדקה במחוון קודם");
  assert.strictEqual(NM.staleLine({ older: [], unknown: [], mine: [], free: [], others: {} }, 0.5), "");
  assert.strictEqual(NM.staleLine(null, 0.5), "");
});
test("staleAsk: the yes says how many works and the cost, $0.6 a work when nothing was measured", () => {
  const ask = NM.staleAsk(4, 0.5);
  assert.ok(ask.includes("4") && ask.includes("$2"), ask);
  assert.ok(NM.staleAsk(3, null).includes("$1.8"), "fallback $0.6 a work");
  assert.strictEqual(NM.staleCost(10, 0.25), 2.5);
  assert.strictEqual(NM.staleCost(3, null), 1.8);
  assert.strictEqual(NM.staleCost(3, 0), 1.8, "a zero average is not a price");
  assert.ok(NM.staleAsk(1, 0.5).includes("עבודה אחת"));
});
test("staleNeeds: asks once per assignment, sig and model, and never while a run is going", () => {
  const prev = { aid: "c2a0", sig: "s1", model: "claude-opus-5-5", data: { older: ["0003"] } };
  assert.strictEqual(NM.staleNeeds(null, { aid: "c2a0", sig: "s1", model: "m", run: false }), true);
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s1", model: "claude-opus-5-5", run: false }), false, "same answer, no new read");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s2", model: "claude-opus-5-5", run: false }), true, "the folder changed");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a1", sig: "s1", model: "claude-opus-5-5", run: false }), true, "another assignment");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s1", model: "claude-sonnet-5-5", run: false }), true, "another model quotes another price");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s9", model: "claude-opus-5-5", run: true }), false, "a run moves sig every poll: no read");
  assert.strictEqual(NM.staleNeeds(null, { aid: "c2a0", sig: "s1", model: "m", run: true }), false);
});

await run();
