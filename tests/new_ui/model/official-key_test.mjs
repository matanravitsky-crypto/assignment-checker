// website/new/model/official-key.js. Run: node tests/new_ui/model/official-key_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { A8 } from "./data.mjs";

test("the official key: only taking it out, and the questions a remark can be about", () => {
  assert.deepStrictEqual(NM.keyOut(A8), { course: "Linear Algebra", assignment: "Assignment 0", remove: true });
  assert.match(NM.KEY_REMOVE_CONFIRM, /Earlier official keys/);
  assert.deepStrictEqual(NM.questionsToPick(A8).map((q) => q.label), ["11", "12", "6"]);
  assert.deepStrictEqual(NM.questionsToPick({ rubric: [], questionLabels: ["1", "כל המטלה"] }), [{ label: "1", points: 0 }]);
  assert.deepStrictEqual(NM.questionsToPick(null), []);
});
test("b64: in chunks of 0x8000, the same as one btoa of the whole file", () => {
  const toB64 = (bin) => Buffer.from(bin, "latin1").toString("base64");
  const big = new Uint8Array(0x8000 * 2 + 17).map((_, i) => (i * 7) % 256);
  assert.strictEqual(NM.b64(big, toB64), Buffer.from(big).toString("base64"));
  assert.strictEqual(NM.b64(new Uint8Array([65, 66, 67]), toB64), "QUJD");
  assert.strictEqual(NM.b64(new Uint8Array(0), toB64), "");
});

await run();
