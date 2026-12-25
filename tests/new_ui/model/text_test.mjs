// website/new/model/text.js. Run: node tests/new_ui/model/text_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("localIso: a time as course_settings writes it (local, with its offset)", () => {
  const at = (y, mo, d, h, mi, s, off) => ({ getFullYear: () => y, getMonth: () => mo - 1, getDate: () => d, getHours: () => h,
    getMinutes: () => mi, getSeconds: () => s, getTimezoneOffset: () => off });
  assert.strictEqual(NM.localIso(at(2026, 12, 21, 9, 5, 7, -120)), "2026-12-21T09:05:07+02:00");
  assert.strictEqual(NM.localIso(at(2026, 1, 2, 23, 59, 0, 330)), "2026-01-02T23:59:00-05:30");
  assert.strictEqual(NM.localIso(at(2026, 6, 1, 0, 0, 0, 0)), "2026-06-01T00:00:00+00:00");
});
test("ltrParts: the commands and the key of NO_KEY are kept left to right; the text is the same text", () => {
  const parts = NM.ltrParts(NM.GRADE_NO_KEY);
  assert.strictEqual(parts.map((p) => p.t).join(""), NM.GRADE_NO_KEY);
  const ltr = parts.filter((p) => p.ltr).map((p) => p.t);
  assert.ok(ltr.some((t) => t.startsWith("ANTHROPIC_API_KEY=")), ltr.join(" | "));
  assert.ok(ltr.includes("claude auth login"), ltr.join(" | "));
  assert.ok(ltr.includes(".env"), ltr.join(" | "));
  assert.ok(parts.filter((p) => !p.ltr).every((p) => !/ANTHROPIC_API_KEY/.test(p.t)));
  assert.deepStrictEqual(NM.ltrParts("שלום"), [{ t: "שלום", ltr: false }]);
  assert.deepStrictEqual(NM.ltrParts(""), []);
});

test("ltrParts: a folder's name in quotes inside a Hebrew line is marked, Hebrew in quotes is not", () => {
  const ltr = (t) => NM.ltrParts(t).filter((p) => p.ltr).map((p) => p.t);
  assert.deepStrictEqual(ltr('נשמרו ב-"1 - Submissions to grade". ה-ZIP נשמר ב-"Backup - Moodle downloads".'), ['"1 - Submissions to grade"', '"Backup - Moodle downloads"']);
  assert.deepStrictEqual(ltr('הכפתור "בדוק" והמספר "12"'), []);
  assert.strictEqual(NM.ltrParts('עברו ל-"Earlier versions"; 0 קבצים').map((p) => p.t).join(""), 'עברו ל-"Earlier versions"; 0 קבצים');
});

await run();
