// website/new/model/understand.js. Run: node tests/new_ui/model/understand_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { csRead } from "./data.mjs";

const UND = { items: [
  { line: "בהגשה 3 לא להוריד על סדר השורות.", kind: "rule" },
  { line: "לא לתת ציון, רק הערות.", kind: "setting", setting: { key: "moodle.mode", value: "none", label: "מה הסטודנטים מקבלים", valueLabel: "רק הערות, בלי ציון" } },
  { line: "להחמיר.", kind: "setting", setting: { key: "level", value: "strict", label: "רמת הבדיקה", valueLabel: "מחמירה" } },
  { line: "טעות חישוב לא מורידה.", kind: "setting", setting: { key: "ignore.calc", value: true, label: "להתעלם מטעויות חישוב", valueLabel: "כן" } },
  { line: "מה עושים עם דף לא נכון?", kind: "question", note: "לא ברור אם הכוונה לכל המטלות או רק להגשה 3" },
] };

test("understandRows: one row per line, with the three kinds' words", () => {
  const r = NM.understandRows(UND);
  assert.deepStrictEqual(r.map((x) => [x.kind, x.label]), [["rule", "כלל לבדיקה"], ["setting", "הגדרה"], ["setting", "הגדרה"],
    ["setting", "הגדרה"], ["question", "לא ברור"]]);
  assert.strictEqual(r[0].line, "בהגשה 3 לא להוריד על סדר השורות.");
  assert.strictEqual(r[0].setting, null);
  assert.deepStrictEqual(r[1].setting, UND.items[1].setting);
  assert.strictEqual(r[1].text, "מה הסטודנטים מקבלים → רק הערות, בלי ציון");
  assert.strictEqual(r[3].text, "להתעלם מטעויות חישוב → כן");
  assert.strictEqual(r[4].note, "לא ברור אם הכוונה לכל המטלות או רק להגשה 3");
  assert.strictEqual(r[0].note, "");
});
test("understandRows: what the page can't use is unclear, never a setting; a bad answer is no rows", () => {
  const r = NM.understandRows({ items: [
    { line: "a", kind: "setting", setting: { key: "rubric.points", value: 5, label: "x", valueLabel: "y" } },
    { line: "b", kind: "setting", setting: { key: "level", value: "harsh", label: "x", valueLabel: "y" } },
    { line: "c", kind: "setting" }, { line: "d", kind: "weird" }, null, "x", { line: "  ", kind: "rule" }] });
  assert.deepStrictEqual(r.map((x) => [x.line, x.kind, x.setting]), [["a", "question", null], ["b", "question", null], ["c", "question", null], ["d", "question", null]]);
  assert.ok(r.every((x) => x.note));
  assert.deepStrictEqual(NM.understandRows(null), []);
  assert.deepStrictEqual(NM.understandRows({ items: "x" }), []);
});
test("applySetting: a copy with exactly that key set; settingIn says when the form already has it", () => {
  const d = NM.csDraft(csRead({ learned: [{ text: "כלל", at: "", by: "" }], free: { text: "טקסט" } }));
  const before = JSON.stringify(d);
  const rows = NM.understandRows(UND);
  const a = NM.applySetting(d, rows[1].setting);
  assert.strictEqual(JSON.stringify(d), before);  // the draft given is not changed
  assert.deepStrictEqual(a, { ...JSON.parse(before), moodle: { ...JSON.parse(before).moodle, mode: "none" } });
  assert.deepStrictEqual(NM.applySetting(d, rows[2].setting), { ...JSON.parse(before), level: "strict" });
  assert.deepStrictEqual(NM.applySetting(d, rows[3].setting), { ...JSON.parse(before), ignore: { calc: true, copy: false } });
  assert.deepStrictEqual(NM.applySetting(d, { key: "rubric.points", value: 5 }), JSON.parse(before));
  assert.deepStrictEqual(NM.applySetting(d, { key: "level", value: "harsh" }), JSON.parse(before));
  assert.strictEqual(NM.settingIn(d, rows[1].setting), false);
  assert.strictEqual(NM.settingIn(a, rows[1].setting), true);
  assert.strictEqual(NM.settingIn(d, { key: "level", value: "normal" }), true);
  assert.strictEqual(NM.csDirty(a, csRead({ learned: [{ text: "כלל", at: "", by: "" }], free: { text: "טקסט" } })), true);  // "שמור" still saves it
});

await run();
