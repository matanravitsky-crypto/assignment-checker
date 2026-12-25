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

test("mathParts: a formula in a grader's note keeps its direction, the words and the punctuation around it stay in the line", () => {
  const ltr = (t) => NM.mathParts(t).filter((p) => p.ltr).map((p) => p.t);
  const same = (t) => assert.strictEqual(NM.mathParts(t).map((p) => p.t).join(""), t);
  const cases = [                                            // as real gradings wrote them, 2026-12-25
    ["נבדק ש-(1,-1) שייכת ל-L2 עם אותו t בשני הרכיבים, ולכן מתלכדים.", ["(1,-1)"]],
    ["ובלעדיה לא נובע A=B.", ["A=B"]],
    ["y=3 ו-x=2, ונקודת החיתוך (2,3).", ["y=3", "x=2", "(2,3)"]],
    ["והפרשים (2,6,4) ו-(0,7,9), שמקיימים", ["(2,6,4)", "(0,7,9)"]],
    ["ונקודת החיתוך (-3,3,-2).", ["(-3,3,-2)"]],
    ["שגוי: \"הישרים מתלכדים\". צריך L∩H=L, כלומר", ["L∩H=L"]],
    ["שכל מעבר הוא שקילות (⟺), כדי", ["(⟺)"]],
    ["2(I)-(II) נותן y=5+3z, אחריו x=-6-5t, וכתוב", ["2(I)-(II)", "y=5+3z", "x=-6-5t"]],
    ["יש לכתוב P=(2,2,-3), לא A=(2,2,-3).", ["P=(2,2,-3)", "A=(2,2,-3)"]],
    ["s=3 ו-t=-2, בדיקה", ["s=3", "t=-2"]],
    ["(הנקודה (1,-1)) והקטע [0,1) פתוח", ["(1,-1)", "[0,1)"]],
    ["x=2, y=-3. לכן", ["x=2", "y=-3"]],
    ["(1, -2, 3) ולא -2", ["(1, -2, 3)", "-2"]],
    ["- 8א: מורידים 2 ב-3 עבודות, 14ג ו-15", []],
    ["הערה בלבד", []], ["", []],
  ];
  for (const [t, want] of cases) { assert.deepStrictEqual(ltr(t), want, t); same(t); }
  same("שורה\n- 8ב: A=B. גרירה\n"); same(")=( ((");
  assert.deepStrictEqual(NM.mathParts(null), []);
  assert.strictEqual(NM.mathIsolated("ש-(1,-1) כאן"), "ש-\u2066(1,-1)\u2069 כאן");
});
