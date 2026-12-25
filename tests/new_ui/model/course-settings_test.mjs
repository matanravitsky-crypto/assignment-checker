// website/new/model/course-settings.js. Run: node tests/new_ui/model/course-settings_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { csRead, sub } from "./data.mjs";

test("freeLines on the prototype's sample lines", () => {
  const r = NM.freeLines("מי שכתב את ההסבר במילים במקום בסימונים לא מאבד נקודות.\nבהגשות 0 ו-1 לא להוריד על סדר השורות.\n- מקבלים גם סימון [v]B\nמה עושים עם מי שהגיש את הדף הלא נכון?");
  assert.deepStrictEqual(r.map((x) => x.kind), ["rule", "rule", "rule", "question"]);
  assert.strictEqual(r[0].scope, "כל ההגשות");
  assert.strictEqual(r[1].scope, "רק הגשות 0 ו-1");
  assert.strictEqual(r[2].text, "מקבלים גם סימון [v]B");
  assert.strictEqual(NM.freeLines("בהגשה 3 לא להוריד")[0].scope, "רק הגשה 3");
  assert.deepStrictEqual(NM.freeLines(""), []);
});
test("csDraft: the form from GET course-settings, as grading and Moodle read it", () => {
  const d = NM.csDraft(csRead({ level: "strict", ignore: { calc: true, copy: false }, at: "2026-12-21T10:00:00+02:00", by: "דנה",
    moodle: { mode: "table", fixed: 100, table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] },
    learned: [{ text: "כלל", at: "2026-12-20T09:00:00+02:00", by: "אורי" }], free: { text: "שורה" } }));
  assert.deepStrictEqual(d, { level: "strict", ignore: { calc: true, copy: false },
    moodle: { mode: "table", fixed: 100, table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] },
    learned: [{ text: "כלל", at: "2026-12-20T09:00:00+02:00", by: "אורי" }], free: { text: "שורה" } });
  // a copy: editing the form never changes what was read
  const r = csRead({ moodle: { mode: "table", fixed: null, table: [{ from: 1, to: 2 }] } });
  NM.csDraft(r).moodle.table[0].from = 9;
  assert.strictEqual(r.moodle.table[0].from, 1);
});
test("csDraft: a value grading or Moodle doesn't know shows as what is in effect", () => {
  const d = NM.csDraft({ level: "harsh", ignore: { calc: "yes", copy: 1 }, moodle: { mode: "x", fixed: "7", table: [{ from: "1", to: 2 }, null, { from: 5, to: 6 }] },
    learned: [{ text: "  " }, null, { text: "כלל", at: 5 }], free: { text: 9 } });
  assert.deepStrictEqual(d, { level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [{ from: 5, to: 6 }] },
    learned: [{ text: "כלל", at: "", by: "" }], free: { text: "" } });
  // fixed without a number, or a table without a row, sends the grade itself (moodle_grade): the form says so
  assert.strictEqual(NM.csDraft(csRead({ moodle: { mode: "fixed", fixed: null, table: [] } })).moodle.mode, "grade");
  assert.strictEqual(NM.csDraft(csRead({ moodle: { mode: "table", fixed: null, table: [] } })).moodle.mode, "grade");
  assert.deepStrictEqual(NM.csDraft(null), NM.csDraft(csRead()));
});
test("csBody: exactly the keys save accepts; what is not in effect goes only when save would take it", () => {
  const d = NM.csDraft(csRead());
  assert.deepStrictEqual(NM.csBody(d), { level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [] },
    learned: [], free: { text: "" } });
  d.moodle = { mode: "fixed", fixed: 150, table: [{ from: 0, to: 0 }, { from: null, to: 5 }, { from: 200, to: 1 }] };
  d.learned = [{ text: "  כלל  ", at: "t", by: "דנה" }];
  const b = NM.csBody(d);
  assert.strictEqual(b.moodle.fixed, 150);  // in effect: sent, and refused below
  assert.deepStrictEqual(b.moodle.table, [{ from: 0, to: 0 }]);  // not in effect: only rows save takes
  assert.deepStrictEqual(b.learned, [{ text: "כלל", at: "t", by: "דנה" }]);
  d.moodle.mode = "table";
  assert.strictEqual(NM.csBody(d).moodle.fixed, null);  // a fixed save would refuse, not in effect
  assert.deepStrictEqual(NM.csBody(d).moodle.table, [{ from: 0, to: 0 }, { from: null, to: 5 }, { from: 200, to: 1 }]);
  d.moodle.fixed = 40;
  assert.strictEqual(NM.csBody(d).moodle.fixed, 40);  // kept for when fixed is chosen again
  d.moodle = { mode: "fixed", fixed: NaN, table: [] };
  assert.strictEqual(NM.csBody(d).moodle.fixed, null);
});
test("csCheck: the refusals of course_settings.save, in Hebrew, before anything is sent", () => {
  const ok = NM.csBody(NM.csDraft(csRead()));
  const with_ = (moodle, rest = {}) => ({ ...ok, moodle: { ...ok.moodle, ...moodle }, ...rest });
  assert.strictEqual(NM.csCheck(ok), "");
  assert.strictEqual(NM.csCheck({ ...ok, level: "harsh" }), "רמת הבדיקה לא תקינה: lenient / normal / strict");
  assert.strictEqual(NM.csCheck({ ...ok, ignore: { calc: 1, copy: false } }), "ההגדרה ״התעלמות״ (calc) צריכה להיות כן או לא");
  assert.strictEqual(NM.csCheck(with_({ mode: "x" })), "מצב ההעלאה למודל לא תקין: grade / fixed / share / table / none");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 150 })), "הציון הקבוע: צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: -1 })), "הציון הקבוע: צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 100 })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 0.5 })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 120 }] })),
    "טבלת ההמרה, שורה 2: הציון במודל צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: null, to: 0 }] })),
    "טבלת ההמרה, שורה 1: הציון בבדיקה צריך להיות מספר בין 0 ל-100");
  // a row "from" above its "to" is a real table (from 50 and up -> 1 in Moodle): save takes it, and so does the page
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 0, to: 0 }, { from: 50, to: 1 }] })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "share" })), "");
  assert.strictEqual(NM.csCheck({ ...ok, learned: [{ text: "x".repeat(501), at: "", by: "" }] }), "כלל 1 ארוך מדי: 501 תווים, עד 500.");
  assert.strictEqual(NM.csCheck({ ...ok, learned: Array.from({ length: 201 }, () => ({ text: "x", at: "", by: "" })) }), "יש יותר מדי כללים: 201, עד 200.");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "א".repeat(5001) } }), "המלל החופשי ארוך מדי: 5001 תווים, עד 5000.");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "א".repeat(5000) } }), "");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "😀".repeat(5000) } }), "");  // characters, as Python counts them
});
test("csCheck: what the page refuses besides save, so a saved setting does what it says", () => {
  const ok = NM.csBody(NM.csDraft(csRead()));
  const with_ = (moodle) => ({ ...ok, moodle: { ...ok.moodle, ...moodle } });
  // save takes these and Moodle would get the grade itself, or one of two rows
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: null })), "בחרתם ציון קבוע במודל: כתבו אותו, מספר בין 0 ל-100.");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [] })), "בטבלת ההמרה אין אף שורה: מוסיפים שורה, או בוחרים דרך אחרת.");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 60, to: 100 }, { from: 60, to: 90 }] })),
    "בטבלת ההמרה יש שתי שורות מציון 60: משאירים אחת.");
  assert.strictEqual(NM.csCheck({ ...ok, learned: [{ text: "  ", at: "", by: "" }] }), "כלל 1 ריק: כותבים אותו או מוחקים אותו.");
});
test("csDirty: the form against what was read", () => {
  const base = csRead({ moodle: { mode: "table", fixed: null, table: [{ from: 0, to: 0 }] }, at: "2026-12-21T10:00:00+02:00", by: "דנה" });
  const d = NM.csDraft(base);
  assert.strictEqual(NM.csDirty(d, base), false);
  d.level = "strict";
  assert.strictEqual(NM.csDirty(d, base), true);
  d.level = "normal";
  d.moodle.table.push({ from: null, to: null });
  assert.strictEqual(NM.csDirty(d, base), true);
  d.moodle.table.pop();
  d.free.text = "x";
  assert.strictEqual(NM.csDirty(d, base), true);
  assert.strictEqual(NM.csDirty(null, base), false);
});
test("csConflict: someone's save since the form was read, mine (another tab, a reply that was lost) or someone else's", () => {
  const base = { at: "2026-12-21T10:00:00+02:00", by: "מתן" };
  assert.strictEqual(NM.csConflict(base, { ...base }, "מתן"), "");
  assert.strictEqual(NM.csConflict({}, {}, "מתן"), "");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "מתן" }, "מתן"), "mine");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "נועה" }, "מתן"), "theirs");
  assert.strictEqual(NM.csConflict({}, { at: "2026-12-21T10:05:00+02:00", by: "נועה" }, "מתן"), "theirs");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "מתן" }, ""), "theirs");  // no name: not provably mine
});
test("mode none: Moodle gets no grade, the form keeps it, save takes it, the samples say nothing", () => {
  const none = { moodle: { mode: "none", fixed: null, table: [] } };
  for (const g of [0, 50, 100]) assert.strictEqual(NM.moodleGrade(none, g, 100), null);
  assert.strictEqual(NM.moodleTry(none, "80"), null);
  assert.strictEqual(NM.moodleSamples(none), null);
  assert.ok(NM.CS_MODES.includes("none") && NM.CS_MODES.indexOf("none") === NM.CS_MODES.length - 1);
  const d = NM.csDraft(csRead(none));
  assert.strictEqual(d.moodle.mode, "none");
  assert.strictEqual(NM.csCheck(NM.csBody(d)), "");
});
test("feedbackOnly: mode none, for an assignment with no Moodle policy of its own", () => {
  const s = (mode) => ({ moodle: { mode } });
  assert.strictEqual(NM.feedbackOnly(s("none"), [], "Assignment 1"), true);
  assert.strictEqual(NM.feedbackOnly(s("none"), [{ folder: "Assignment 0", slot: 0 }], "Assignment 1"), true);
  assert.strictEqual(NM.feedbackOnly(s("none"), [{ folder: "Assignment 0", slot: 0 }], "Assignment 0"), false);
  assert.strictEqual(NM.feedbackOnly(s("none"), null, "Assignment 0"), true);
  for (const m of ["grade", "fixed", "share", "table", "x", undefined]) assert.strictEqual(NM.feedbackOnly(s(m), [], "Assignment 1"), false, m);
  assert.strictEqual(NM.feedbackOnly(null, [], "Assignment 1"), false);
  assert.strictEqual(NM.NO_GRADES_LINE, "הקורס מוגדר 'רק הערות': לא עולים ציונים למודל");
});
test("gradedBefore: the graded works of the course's assignments, without those with a policy of their own", () => {
  const asgs = [{ folder: "Assignment 0", subs: [sub("0001", "graded"), sub("0002", "returned")] },
    { folder: "Assignment 1", subs: [sub("0001", "graded"), sub("0002", "pulled")] }, { folder: "Assignment 2", empty: true, subs: [] }];
  assert.strictEqual(NM.gradedBefore(asgs, []), 3);
  assert.strictEqual(NM.gradedBefore(asgs, [{ folder: "Assignment 0" }]), 1);
  assert.strictEqual(NM.gradedBefore(asgs, null), 3);
  assert.strictEqual(NM.gradedBefore(null, null), 0);
});

await run();
