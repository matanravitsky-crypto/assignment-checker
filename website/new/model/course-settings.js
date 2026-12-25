// The course settings (moodle/course_settings.py): the form, what is wrong in it, and the body of its save.
import { countsOf } from "./assignments.js";
import { nonBlank } from "./grading.js";
import { inRange, isNum, validRow } from "./moodle-grade.js";
import { chars } from "./text.js";

// the free text of the course settings: every line a rule, a line with ? or "לא בטוח" a question (the prototype's understand())
export function freeLines(text) {
  return String(text || "").split("\n").map((l) => l.replace(/^\s*([-•*]|\d+[.)])\s*/, "").trim()).filter(Boolean).map((l) => {
    const m = l.match(/בהגש(?:ה|ות)\s+([0-9][0-9 ,ו-]*)/);
    return { text: l, kind: /\?\s*$|לא בטוח/.test(l) ? "question" : "rule", scope: m ? (/^\d+$/.test(m[1].trim()) ? `רק הגשה ${m[1].trim()}` : `רק הגשות ${m[1].trim().replace(/ ו-?/g, " ו-")}`) : "כל ההגשות" };
  });
}

// ---------- the course settings page (moodle/course_settings.py: DEFAULT, LEVELS, MODES, save) ----------
export const CS_LEVELS = ["lenient", "normal", "strict"], CS_MODES = ["grade", "fixed", "share", "table", "none"];
export const CS_MAX = { learned: 200, learnedText: 500, freeText: 5000 };

// The form, from GET api/new/course-settings (course_settings.read: DEFAULT with the newest file over it, not checked).
// A value grading or Moodle doesn't know shows as the one in effect (grading/course_rules.text, moodle_grade): an
// unknown level is normal, an `ignore` not exactly true is off, an unknown mode, "fixed" without a number and "table"
// without a row are "grade", a row or a rule they skip is not there. A copy: the form never changes what was read
export function csDraft(r) {
  r = r && typeof r === "object" ? r : {};
  const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
  const ig = obj(r.ignore), m = obj(r.moodle), free = obj(r.free);
  const table = (Array.isArray(m.table) ? m.table : []).filter(validRow).map((x) => ({ from: x.from, to: x.to }));
  let mode = CS_MODES.includes(m.mode) ? m.mode : "grade";
  if ((mode === "fixed" && !isNum(m.fixed)) || (mode === "table" && !table.length)) mode = "grade";
  return {
    level: CS_LEVELS.includes(r.level) ? r.level : "normal",
    ignore: { calc: ig.calc === true, copy: ig.copy === true },
    moodle: { mode, fixed: isNum(m.fixed) ? m.fixed : null, table },
    learned: (Array.isArray(r.learned) ? r.learned : []).filter((x) => x && typeof x === "object" && nonBlank(x.text))
      .map((x) => ({ text: x.text, at: typeof x.at === "string" ? x.at : "", by: typeof x.by === "string" ? x.by : "" })),
    free: { text: typeof free.text === "string" ? free.text : "" },
  };
}

// The body's `settings` for POST api/new/course-settings: exactly the keys save takes. The fixed grade and the table
// of a mode that is not chosen go along only when save would take them (so switching back finds them), and are
// never a reason to refuse: nobody sees them
export function csBody(d) {
  const m = d.moodle, row = (r) => ({ from: r.from, to: r.to });
  const fixed = m.mode === "fixed" ? (isNum(m.fixed) ? m.fixed : null) : inRange(m.fixed) ? m.fixed : null;
  const table = m.mode === "table" ? m.table.map(row) : m.table.filter((r) => inRange(r.from) && inRange(r.to)).map(row);
  return {
    level: d.level, ignore: { calc: d.ignore.calc === true, copy: d.ignore.copy === true }, moodle: { mode: m.mode, fixed, table },
    learned: d.learned.map((x) => ({ text: String(x.text ?? "").trim(), at: String(x.at ?? ""), by: String(x.by ?? "") })),
    free: { text: String(d.free.text ?? "") },
  };
}

// Why save would refuse this body ("" = it takes it): course_settings._validate's refusals, in its words, and a few
// more of the page's, so that what is saved does what it says: "fixed" with no grade and "table" with no row (Moodle
// would get the grade itself), two rows from the same grade (only one of them counts), a rule with no text (grading
// skips it). A row whose "from" is above its "to" is fine: from 50 and up, 1 in Moodle
export function csCheck(b) {
  const range = "צריך להיות מספר בין 0 ל-100";
  if (!CS_LEVELS.includes(b.level)) return `רמת הבדיקה לא תקינה: ${CS_LEVELS.join(" / ")}`;
  for (const k of ["calc", "copy"]) if (typeof b.ignore[k] !== "boolean") return `ההגדרה ״התעלמות״ (${k}) צריכה להיות כן או לא`;
  const m = b.moodle;
  if (!CS_MODES.includes(m.mode)) return `מצב ההעלאה למודל לא תקין: ${CS_MODES.join(" / ")}`;
  if (m.mode === "fixed" && m.fixed == null) return "בחרתם ציון קבוע במודל: כתבו אותו, מספר בין 0 ל-100.";
  if (m.fixed != null && !inRange(m.fixed)) return `הציון הקבוע: ${range}`;
  if (m.mode === "table" && !m.table.length) return "בטבלת ההמרה אין אף שורה: מוסיפים שורה, או בוחרים דרך אחרת.";
  for (const [i, r] of m.table.entries()) {
    if (!inRange(r.from)) return `טבלת ההמרה, שורה ${i + 1}: הציון בבדיקה ${range}`;
    if (!inRange(r.to)) return `טבלת ההמרה, שורה ${i + 1}: הציון במודל ${range}`;
  }
  if (m.mode === "table") {
    const seen = new Set();
    for (const r of m.table) {
      if (seen.has(r.from)) return `בטבלת ההמרה יש שתי שורות מציון ${r.from}: משאירים אחת.`;
      seen.add(r.from);
    }
  }
  if (b.learned.length > CS_MAX.learned) return `יש יותר מדי כללים: ${b.learned.length}, עד ${CS_MAX.learned}.`;
  for (const [i, x] of b.learned.entries()) {
    if (!nonBlank(x.text)) return `כלל ${i + 1} ריק: כותבים אותו או מוחקים אותו.`;
    if (chars(x.text) > CS_MAX.learnedText) return `כלל ${i + 1} ארוך מדי: ${chars(x.text)} תווים, עד ${CS_MAX.learnedText}.`;
  }
  if (chars(b.free.text) > CS_MAX.freeText) return `המלל החופשי ארוך מדי: ${chars(b.free.text)} תווים, עד ${CS_MAX.freeText}.`;
  return "";
}

// the form differs from what was read (no form: no)
export const csDirty = (d, read) => !!d && JSON.stringify(csBody(d)) !== JSON.stringify(csBody(csDraft(read)));

// ---------- "רק הערות, בלי ציון" (course_settings mode "none", grades.feedback_only) ----------
// The return draws its grades line from the course's settings, not from the server: no grade goes up, and that is no error
export const NO_GRADES_LINE = "הקורס מוגדר 'רק הערות': לא עולים ציונים למודל";
// the course says "only comments" for this assignment: mode none, and the assignment has no Moodle policy of its own
// (`own`: ownPolicy of GET course-settings; none known = none of its own, as the server's list says when it is there)
export const feedbackOnly = (settings, own, folder) => !!settings && typeof settings === "object" && !!settings.moodle
  && settings.moodle.mode === "none" && !(Array.isArray(own) && own.some((x) => x && x.folder === folder));
// the works already graded in the course's assignments that follow its setting: their marked PDFs keep the summary page
// they were drawn with (grade and points) until they are graded again
export const gradedBefore = (asgs, own) => (Array.isArray(asgs) ? asgs : [])
  .filter((A) => A && !(Array.isArray(own) && own.some((x) => x && x.folder === A.folder)))
  .reduce((n, A) => n + countsOf(A).graded, 0);

// what the page finds when it reads the settings again before a save: "" nobody saved since `base` was read, "mine"
// a newer save under my name (another tab, or a save whose answer was lost), "theirs" someone else's (or no name)
export function csConflict(base, now, me) {
  const b = base || {}, n = now || {};
  if ((n.at || null) === (b.at || null) && (n.by || null) === (b.by || null)) return "";
  return me && n.by === me ? "mine" : "theirs";
}
