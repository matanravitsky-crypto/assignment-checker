// website/new/model/integrity.js. Run: node tests/new_ui/model/integrity_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { IA0, STUCK, SYNC_A0, doctor } from "./data.mjs";

test("integrityOf: errors and warnings both in the text, info lines never shown, no report or no list is no problem", () => {
  const info = { code: "x", message: "ידיעה", level: "info", where: "", number: null };
  const bad = { code: "key_unreadable", message: "המפתח לא נקרא", level: "reject", where: "Key", number: null };
  const r = NM.integrityOf([doctor(SYNC_A0, [bad, STUCK, STUCK, info])], IA0);
  assert.strictEqual(r.problems.length, 3);
  assert.strictEqual(r.text, "שלמות הנתונים: 1 שגיאות, 2 אזהרות");
  assert.strictEqual(NM.integrityOf([doctor(SYNC_A0, [info])], IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf([], IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf(null, IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf([doctor(SYNC_A0, [STUCK])], null).problems.length, 0);
  assert.strictEqual(NM.integrityOf([{ ...doctor(SYNC_A0, [STUCK]), course: "2026-2027/B/Linear Algebra" }], IA0).problems.length, 0);  // the same folder name in another semester
});

await run();
