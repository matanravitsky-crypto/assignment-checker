// website/new/model/rubric/calibration.js. Run: node tests/new_ui/model/rubric/calibration_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { code, run, test } from "../../page.mjs";

test("calibrationUncounted: one line on the works graded before the rubric was delivered from the site (Ruling F-minors b)", () => {
  assert.strictEqual(NM.calibrationUncounted({ uncounted: 12, graded: 3 }), "12 עבודות נבדקו לפני שהמכוון נמסר מהאתר, ולכן אינן נספרות בכיול");
  assert.strictEqual(NM.calibrationUncounted({ uncounted: 1 }), "עבודה אחת נבדקה לפני שהמכוון נמסר מהאתר, ולכן אינה נספרת בכיול");
  for (const c of [{ uncounted: 0 }, {}, null, { uncounted: 4, imported: true }]) assert.strictEqual(NM.calibrationUncounted(c), "", JSON.stringify(c));
  const html = code("rbCalibrationHTML");
  assert.ok(html.includes("NM.calibrationUncounted(c)"), html);
});
test("calibration: not before the works are there, a yes with the cost first, imported and a running job are told apart", () => {
  const wait = { graded: 38, needed: 12, ok: false, cost: "≈ 15–25K טוקנים", imported: false, last: null };
  const ready = { ...wait, graded: 61, needed: 0, ok: true };
  assert.strictEqual(NM.calibrationState(null, null), "none");
  assert.strictEqual(NM.calibrationState(wait, null), "waiting");
  assert.strictEqual(NM.calibrationState(ready, null), "ready");
  assert.strictEqual(NM.calibrationState({ ...ready, imported: true }, null), "imported");
  assert.strictEqual(NM.calibrationState({ ...wait, error: "קובץ לא נקרא" }, null), "error");
  assert.strictEqual(NM.calibrationState(ready, { running: true, kind: "calibrate" }), "running");
  assert.strictEqual(NM.calibrationState(ready, { running: true, kind: "round" }), "ready");            // another kind of job is not a calibration
  assert.strictEqual(NM.calibrationState(ready, { running: false, kind: "calibrate" }), "ready");
  assert.strictEqual(NM.calibrationLine(wait, null), "כיול המכוון נפתח אחרי 50 עבודות שנבדקו לפיו. עד עכשיו נבדקו 38");
  assert.strictEqual(NM.calibrationLine(ready, null), "כיול מ-61 עבודות שנבדקו");
  assert.ok(NM.calibrationLine({ ...ready, imported: true }, null).includes("אי אפשר לכייל"));
  assert.strictEqual(NM.calibrationLine({ ...wait, error: "קובץ לא נקרא" }, null), "קובץ לא נקרא");
  assert.strictEqual(NM.calibrationLine(null, null), "");
  // Ruling T15-second: open dilemmas of an earlier round keep the button off, and the line says why and what to do
  assert.strictEqual(NM.calibrationState({ ...ready, open: 2 }, null), "open");
  assert.strictEqual(NM.calibrationState({ ...ready, open: 0 }, null), "ready");
  assert.strictEqual(NM.calibrationState({ ...ready, open: 2 }, { running: true, kind: "calibrate" }), "running");
  const open = NM.calibrationLine({ ...ready, open: 2 }, null);
  assert.ok(open.includes("2 שאלות פתוחות מכיול קודם") && open.includes("עונים עליהן") && open.includes("לפני כיול נוסף"), open);
  const ask = NM.calibrateAsk(ready);
  assert.ok(ask.startsWith("≈ 15–25K טוקנים") && ask.includes("61 העבודות") && ask.includes("לכייל את המכוון?") && ask.includes("הניקוד לא משתנה"), ask);
  assert.strictEqual(NM.CALIBRATE_COST, "≈ 15–25K טוקנים");
});

await run();
