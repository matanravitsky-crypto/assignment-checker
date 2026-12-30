// website/new/model/rubric/remarks.js. Run: node tests/new_ui/model/rubric/remarks_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("patchLine: one line per patch, in words", () => {
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "add", desc: "מחסיר איבר משותף", type: "חישוב", regular: "2", strict: "3" }),
    "שורה חדשה, קבוצות 11 א: מחסיר איבר משותף (חישוב, מורידים 2)");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "reword", old_desc: "מחסיר איבר", desc: "מחסיר איבר מהחיתוך" }),
    "ניסוח חדש, קבוצות 11 א: מחסיר איבר ← מחסיר איבר מהחיתוך");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 12", letter: "ב", action: "note", note: "מקבלים גם סימון אחר" }), "הערה לסעיף, קבוצות 12 ב: מקבלים גם סימון אחר");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "points", desc: "מחסיר איבר", regular: "0", strict: "1", was: "2" }),
    "שינוי הורדה, קבוצות 11 א: מחסיר איבר: במקום 2 מורידים 0");
  assert.ok(NM.patchLine({ q: "1", letter: "", action: "points" }).startsWith("? 1:"));        // never mistaken for a real patch
});
test("remarkCheck and remarkBody: a text from 1 to 1000 characters, the empty fields left out", () => {
  assert.ok(NM.remarkCheck(""));
  assert.ok(NM.remarkCheck("   "));
  assert.strictEqual(NM.remarkCheck("ההורדה גבוהה"), "");
  assert.strictEqual(NM.remarkCheck("א".repeat(1000)), "");
  assert.ok(NM.remarkCheck("א".repeat(1001)).includes("1000"));
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  assert.deepStrictEqual(NM.remarkBody(A, { text: " הערה ", number: "0003", q: "קבוצות 11", letter: "" }, "review"),
    { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 0", text: "הערה", source: "review", number: "0003", q: "קבוצות 11" });
  assert.strictEqual(NM.remarkBody(A, { text: "x" }).source, "rubric");
  assert.strictEqual(NM.remarkWhere({ number: "0003", q: "קבוצות 11", letter: "א" }), "עבודה 0003 · קבוצות 11 · סעיף א");
  assert.strictEqual(NM.remarkWhere({}), "");
  assert.strictEqual(NM.remarkSource("review"), "מהבדיקה");
});
test("patchesLeft: the patches of a round not yet in the draft; roundAsk shows the cost first", () => {
  assert.deepStrictEqual(NM.patchesLeft({ patches: [{}, {}, {}], accepted: [1] }), [0, 2]);
  assert.deepStrictEqual(NM.patchesLeft({ patches: [{}] }), [0]);
  assert.deepStrictEqual(NM.patchesLeft(null), []);
  const ask = NM.roundAsk(2);
  assert.ok(ask.startsWith("≈ 10–30K טוקנים") && ask.includes("לכנס את הוועדה על 2 הערות?"), ask);
  assert.ok(NM.roundAsk(1).includes("על 1 הערה?"));
  assert.strictEqual(NM.ROUND_COST, "≈ 10–30K טוקנים");
});
test("pending remarks: isolated per assignment, added once, kept on anything but success or a content rejection", () => {
  const mk = (o) => ({ course: "2026-2027/A/Linear Algebra", assignment: "Assignment 0", text: "ההורדה גבוהה", source: "review", number: "0003", q: "קבוצות 11", ...o });
  const a = mk(), b = mk({ assignment: "Assignment 1" }), c = mk({ text: "אחרת" });
  let q = NM.pendingAdd([], a);
  q = NM.pendingAdd(q, a);                                                    // no double entry (a double click, a retry of the same save)
  assert.strictEqual(q.length, 1);
  q = NM.pendingAdd(NM.pendingAdd(q, b), c);
  assert.strictEqual(q.length, 3);
  assert.deepStrictEqual(NM.pendingFor(q, a.course, "Assignment 0"), [a, c]);          // per assignment
  assert.deepStrictEqual(NM.pendingFor(q, a.course, "Assignment 1"), [b]);
  assert.deepStrictEqual(NM.pendingFor(q, "other", "Assignment 0"), []);
  assert.strictEqual(NM.pendingAdd(q, { text: "  ", course: "x", assignment: "y" }).length, 3);   // an empty or unaddressed body is never queued
  assert.strictEqual(NM.pendingAdd(null, a).length, 1);
  for (const [status, data] of [[409, { names: ["x.json"] }], [409, { who: "p", since: "t" }], [500, {}], [0, {}], [404, {}], [400, { error: "קובץ ההערות לא נקרא" }], [400, {}], [400, { kind: "other" }]])
    assert.strictEqual(NM.pendingAfterSend(q, a, status, data).length, 3, `${status} ${JSON.stringify(data)}`);        // kept
  assert.deepStrictEqual(NM.pendingAfterSend(q, a, 200, {}), [b, c]);                            // sent: gone, the others stay
  assert.deepStrictEqual(NM.pendingAfterSend(q, c, 400, { kind: "content", error: "x" }), [a, b]);   // the text itself refused: gone
  assert.strictEqual(q.length, 3);                                                              // the input list is never changed
});

test("teachBody: for the whole course, with the note it is about; it waits in the same queue and is not the rubric's", () => {
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  const b = NM.teachBody(A, { text: " הנימוק במילים מספיק ", note: "חסר נימוק", number: "0003", q: "2א" });
  assert.deepStrictEqual(b, { to: "course", course: A.courseFolder, assignment: "Assignment 0", text: "הנימוק במילים מספיק", note: "חסר נימוק", number: "0003", q: "2א" });
  assert.strictEqual(NM.teachBody(A, { text: "x", note: "", missed: true }).missed, true);
  assert.ok(!("q" in NM.teachBody(A, { text: "x", q: undefined })));
  const r = NM.remarkBody(A, { text: b.text, number: "0003", q: "2א" }, "review"), q = NM.pendingAdd(NM.pendingAdd(NM.pendingAdd([], b), r), b);
  assert.strictEqual(q.length, 2);
  assert.deepStrictEqual(NM.pendingFor(q, A.courseFolder, "Assignment 0"), [r]);
  assert.deepStrictEqual(NM.pendingAfterSend(q, b, 200, {}), [r]);
});
test("the voices of a round: names in Hebrew, and no raw fields of the answer", () => {
  const said = 'solver: ב-8א הציב שתי נקודות.\n**ta**: מוסיפים שורה.\ngrader: שאלה פתוחה: סעיף ב.\npatches: [{"q":"8"}]\nquestions: []';
  assert.strictEqual(NM.voicesText(said), "הפותר: ב-8א הציב שתי נקודות.\n**המתרגל**: מוסיפים שורה.\nהבודק: שאלה פתוחה: סעיף ב.");
  assert.strictEqual(NM.voicesText("המרצה: מסכים"), "המרצה: מסכים");
  assert.strictEqual(NM.voicesText(null), "");
});

await run();
