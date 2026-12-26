// website/new/model/official-key.js. Run: node tests/new_ui/model/official-key_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { A8 } from "./data.mjs";

test("the official key: its questions, draft, missing points, body (website/app.js keyDraft, officialKeyPanel, saveOfficialKey)", () => {
  const A = { ...A8, officialKey: { files: [], text: "פתרון", points: { 11: 30 } } };
  assert.deepStrictEqual(NM.keyQuestions(A).map((q) => q.label), ["11", "12", "6"]);
  assert.deepStrictEqual(NM.keyQuestions({ rubric: [], questionLabels: ["1", "2"] }), [{ label: "1", points: 0 }, { label: "2", points: 0 }]);
  const d = NM.keyDraft(A);
  assert.deepStrictEqual(d, { file: null, text: "פתרון", points: { 11: 30 } });
  d.points[11] = 31;
  assert.strictEqual(A.officialKey.points[11], 30);  // a copy
  assert.strictEqual(NM.keyHint(A, d), "ריק = הניקוד מהמחוון.");
  const noRubric = { rubric: [], questionLabels: ["1", "2"] }, nd = { file: null, text: "", points: { 1: "10", 2: "" } };
  assert.deepStrictEqual(NM.keyMissing(noRubric, nd).map((q) => q.label), ["2"]);
  assert.strictEqual(NM.keyHint(noRubric, nd), "אין ציונים בלי ניקוד לכל שאלה: חסר ל2.");
  assert.deepStrictEqual(NM.keyBody(A, { text: "t", points: { 11: "30", 12: "", 6: null } }),
    { course: "Linear Algebra", assignment: "Assignment 0", text: "t", points: { 11: 30 } });
  assert.deepStrictEqual(NM.keyBody(A, d, { file: { name: "k.pdf", data: "QUJD" } }),
    { course: "Linear Algebra", assignment: "Assignment 0", fileName: "k.pdf", data: "QUJD", text: "פתרון", points: { 11: 31 } });
  assert.deepStrictEqual(NM.keyBody(A, d, { remove: true }), { course: "Linear Algebra", assignment: "Assignment 0", remove: true });
  assert.match(NM.KEY_REMOVE_CONFIRM, /Earlier official keys/);
});
test("b64: in chunks of 0x8000, the same as one btoa of the whole file", () => {
  const toB64 = (bin) => Buffer.from(bin, "latin1").toString("base64");
  const big = new Uint8Array(0x8000 * 2 + 17).map((_, i) => (i * 7) % 256);
  assert.strictEqual(NM.b64(big, toB64), Buffer.from(big).toString("base64"));
  assert.strictEqual(NM.b64(new Uint8Array([65, 66, 67]), toB64), "QUJD");
  assert.strictEqual(NM.b64(new Uint8Array(0), toB64), "");
});
test("keyDirty: a file chosen, another text or other points; not the same points typed as strings", () => {
  const A = { ...A8, officialKey: { text: "x", points: { 11: 30 } } };
  assert.strictEqual(NM.keyDirty(A, NM.keyDraft(A)), false);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "x", points: { 11: "30" } }), false);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "y", points: { 11: 30 } }), true);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "x", points: { 11: 30, 12: 5 } }), true);
  assert.strictEqual(NM.keyDirty(A, { file: { name: "k.pdf" }, text: "x", points: { 11: 30 } }), true);
  assert.strictEqual(NM.keyDirty(A8, NM.keyDraft(A8)), false);  // no key yet, nothing typed
});

await run();
