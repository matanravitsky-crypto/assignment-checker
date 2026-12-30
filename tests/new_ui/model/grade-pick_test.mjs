// website/new/model/grade-pick.js. Run: node tests/new_ui/model/grade-pick_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

const A = { subs: [
  { id: "0001", status: "graded", claim: { who: "מתן" } },
  { id: "0002", status: "pulled", claim: { who: "מתן" } },
  { id: "0003", status: "pulled", claim: null },
  { id: "0012", status: "pulled", claim: null, failed: "Claude לא ענה" },
  { id: "0013", status: "pulled", claim: { who: "נועה" } },
  { id: "0112", status: "grading", claim: { who: "מתן" } },
  { id: "0120", status: "returned", claim: null },
] };
const ids = (r) => r.tiles.map((t) => t.id);

test("the map: what each work is, and what can be pointed at", () => {
  const { tiles, counts } = NM.pickTiles(A, "מתן", "all", "");
  assert.deepStrictEqual(tiles.map((t) => [t.id, t.kind, t.can]), [["0001", "graded", false], ["0002", "mine", true], ["0003", "free", true],
    ["0012", "failed", true], ["0013", "held", false], ["0112", "grading", false], ["0120", "graded", false]]);
  assert.deepStrictEqual(counts, { left: 5, done: 2, all: 7 });
  assert.ok(tiles.every((t) => NM.TILE_TEXT[t.kind]));
});
test("the filters, and a search that looks in all the works", () => {
  assert.deepStrictEqual(ids(NM.pickTiles(A, "מתן", "left", "")), ["0002", "0003", "0012", "0013", "0112"]);
  assert.deepStrictEqual(ids(NM.pickTiles(A, "מתן", "done", "")), ["0001", "0120"]);
  assert.deepStrictEqual(ids(NM.pickTiles(A, "מתן", "left", " 12")), ["0012", "0112", "0120"]);
  assert.deepStrictEqual(NM.pickTiles(null, "מתן", "left", "").counts, { left: 0, done: 0, all: 0 });
});
test("only what can still be graded is sent: a work taken or graded since it was pointed at stays out", () => {
  assert.deepStrictEqual(NM.pickedIds(A, "מתן", ["0013", "0012", "0002", "0001", "9999"]), ["0002", "0012"]);
  assert.deepStrictEqual(NM.pickedIds(A, "נועה", ["0013", "0002"]), ["0013"]);
  assert.deepStrictEqual(NM.pickedIds(A, "מתן", null), []);
});
test("a typed number is one work", () => {
  assert.strictEqual(NM.pickTyped(A, "מתן", "12"), "0012");
  assert.strictEqual(NM.pickTyped(A, "מתן", "0003"), "0003");
  for (const no of ["", "13", "1", "x", "999", null]) assert.strictEqual(NM.pickTyped(A, "מתן", no), null, String(no));
});
await run();
