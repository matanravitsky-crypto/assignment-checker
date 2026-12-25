// website/new/model/rubric/tex.js. Run: node tests/new_ui/model/rubric/tex_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("texLine: missing, not checked yet, ready, not ready, installing, checking", () => {
  assert.strictEqual(NM.texLine({ found: false }), "חסר MiKTeX במחשב הזה: התקנה של בערך ג'יגה אחד, 5 עד 15 דקות");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: true }), "MiKTeX מוכן");
  assert.strictEqual(NM.texLine({ found: true, checked: false, ok: false }), "MiKTeX נמצא ועוד לא נבדק: כדאי ללחוץ על בדיקה");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: false, message: "בניית PDF לא הצליחה: x" }), "MiKTeX לא מוכן: בניית PDF לא הצליחה: x");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: false }), "MiKTeX לא מוכן");
  assert.strictEqual(NM.texLine({ found: false, install: { running: true, message: "מתקינים MiKTeX" } }), "מתקינים MiKTeX");
  assert.strictEqual(NM.texLine({ found: false, install: { running: true } }), "מתקינים MiKTeX…");
  assert.strictEqual(NM.texLine({ found: true, check: { running: true } }), "בודקים שה-PDF נבנה…");
  assert.strictEqual(NM.texLine({ found: false, install: { running: false, error: "ההתקנה נכשלה: x" } }), "ההתקנה נכשלה: x");
  assert.strictEqual(NM.texLine(null), "");
});
test("texBusy and the install question", () => {
  assert.strictEqual(NM.texBusy({ install: { running: true } }), true);
  assert.strictEqual(NM.texBusy({ check: { running: true } }), true);
  assert.strictEqual(NM.texBusy({ install: { running: false }, check: null }), false);
  assert.strictEqual(NM.texBusy(null), false);
  for (const part of ["ג'יגה אחד", "5 עד 15 דקות", "Python 3.12", "pymupdf", "pillow"]) assert.ok(NM.TEX_INSTALL_ASK.includes(part), part);
});

await run();
