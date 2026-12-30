// The review of the works: the list's filters, a draft of the person's changes to one work, and the body of POST api/review.
import { flagged, isGraded, needsPerson, subsOf } from "./assignments.js";
import { deductOf, questionOf } from "./questions.js";
import { mistakeRows } from "./statistics.js";
import { round } from "./text.js";

// the common mistakes of one question: [{text, count}], the most common first, then by text
export const commonMistakes = (a, qi, limit = 8) => mistakeRows(a).filter((m) => m.q === qi)
  .map((m) => ({ text: m.text, count: m.count })).sort((x, y) => y.count - x.count || (x.text < y.text ? -1 : x.text > y.text ? 1 : 0)).slice(0, limit);
// what a TA can pick for a note on question qi of work `sub`: the rubric's deductions, the assignment's common mistakes
// (with their count), then the text Claude itself wrote on this work. At most 6. The same as website/app.js readyComments
export function readyComments(a, qi, sub) {
  const q = (a.rubric || [])[qi] || {}, out = new Map();
  (q.deductions || []).forEach((d) => out.set(d.text, { text: d.text, pts: d.points, src: "rubric", n: 0 }));
  mistakeRows(a).filter((m) => m.q === qi).slice(0, 8).forEach((m) => {
    if (out.has(m.text)) out.get(m.text).n = m.count;
    else out.set(m.text, { text: m.text, pts: m.ded, src: "common", n: m.count });
  });
  const mine = ((sub || {}).mistakes || [])[qi] || [];
  mine.forEach((t) => {
    if (!out.has(t)) out.set(t, { text: t, pts: mine.length === 1 && sub.q ? Number(q.points) - Number(sub.q[qi]) : null, src: "claude", n: 0 });
  });
  return [...out.values()].slice(0, 6);
}

export const FILTERS =["all", "todo", "seen", "person", "edited", "sel"];
export function filterWorks(subs, { filter, query, seen, sel }) {
  seen = seen || new Set(); sel = sel || new Set();
  const q = String(query || "").trim();
  const test = {
    all: () => true,
    todo: (s) => isGraded(s) && !seen.has(s.id),
    seen: (s) => seen.has(s.id),
    person: needsPerson,
    edited: (s) => !!s.approved,
    sel: (s) => sel.has(s.id),
  }[filter] || (() => true);
  return subs.filter(test).filter((s) => !q || String(s.id).includes(q));
}

// new points per question after the editor's changes; edits: {i, deduct} | {i, remove:true} | {add:true, part, deduct}.
// A question moves by what its notes take now against what they took (points the notes don't explain stay). A question
// at 0 whose notes take more than its points was cut at 0: it stays at 0 until they take less, then it is its points
// minus them. A question no edit touches keeps its points.
export function pointsAfterEdits(a, sub, edits) {
  const rubric = (a && a.rubric) || [];
  const q = rubric.map((_, i) => Number((sub.q || [])[i]) || 0);
  const marks = sub.marks || [];
  const taken = rubric.map(() => 0);  // what the notes take from each question before the edits
  marks.forEach((m) => { const qi = questionOf(a, m.part); if (qi >= 0) taken[qi] += deductOf(m); });
  const after = [...taken], touched = new Set();
  const move = (qi, by) => { if (qi >= 0) { after[qi] += by; touched.add(qi); } };
  for (const e of edits || []) {
    if (e.add) { move(questionOf(a, e.part), Number(e.deduct) || 0); continue; }
    const m = marks[e.i];
    if (!m) continue;
    move(questionOf(a, m.part), (e.remove ? 0 : Number(e.deduct) || 0) - deductOf(m));
  }
  return q.map((p, i) => {
    if (!touched.has(i)) return round(p, 2);
    const full = Number(rubric[i].points) || 0, start = p === 0 && taken[i] > full ? full : p + taken[i];
    return round(Math.min(full, Math.max(0, start - after[i])), 2);
  });
}

// the review of one work: a draft of the person's changes, and the body of POST api/review.
// the works of the review page: graded ones, and ones that need a person (also when their grading failed)
export const reviewable = (a) => subsOf(a).filter((s) => isGraded(s) || flagged(s));

// when Claude graded the work (its grading notes; a person's edit does not move it), and all of the assignment's as one
// text: what was read of the grading before it changed (a grade's history, who went over what) is read again
export const gradedWhen = (s) => String(((s && s.gradedWith) || {}).at || "");
export const gradedSig = (a) => subsOf(a).map(gradedWhen).join("|");

// a mark's box in thousandths of its page. One thinner than 5 is widened around its middle, as
// grade_edit._move_marks needs (website/app.js wide/sendBox, copied)
export const BOX = ["x0", "y0", "x1", "y1"], MIN_BOX = 5;
const wide = (lo, hi) => {
  if (hi - lo >= MIN_BOX) return [lo, hi];
  const at = Math.min(1000 - MIN_BOX, Math.max(0, (lo + hi - MIN_BOX) / 2));
  return [at, at + MIN_BOX];
};
export const sendBox = (b) => { const [x0, x1] = wide(b.x0, b.x1), [y0, y1] = wide(b.y0, b.y1); return { x0, y0, x1, y1 }; };

// a note of my own, placed by a click at (x, y) of the page: 220 x 48 around it, kept inside the page
const NEW_W = 220, NEW_H = 48;
export function newBox(x, y) {
  const at = (v, size) => round(Math.min(1000 - size, Math.max(0, Number(v) - size / 2)), 1);
  const x0 = at(x, NEW_W), y0 = at(y, NEW_H);
  return { x0, y0, x1: x0 + NEW_W, y1: y0 + NEW_H };
}

// a click at (cx, cy) of a page whose box is r (getBoundingClientRect): its place in thousandths, inside the page
export function pointAt(r, cx, cy) {
  if (!r || !r.width || !r.height) return null;
  const at = (v) => round(Math.min(1000, Math.max(0, v)), 1);
  return { x: at((1000 * (cx - r.left)) / r.width), y: at((1000 * (cy - r.top)) / r.height) };
}
// the points a note takes, one step of the stepper: half points, from 0 to the question's points
export const stepDeduct = (cur, by, max) => Math.min(Number(max) || 0, Math.max(0, Math.round(((Number(cur) || 0) + by) * 2) / 2));

// the same note text with other spaces is the same note (the server compares " ".join(text.split()))
export const noteText = (t) => String(t ?? "").split(/\s+/).filter(Boolean).join(" ");

// A draft: {base: subSig(sub) when the editing began, edits: {i: {text?, deduct?, box?, at?, remove?}}, adds: [{page, x0..y1, text,
// part, deduct}], feedback?}. What changed in an edit of mark i (nothing: null).
function editOf(sub, d, i) {
  const e = d && d.edits && d.edits[i], m = (sub.marks || [])[i];
  if (!e || !m) return null;
  if (e.remove) return { remove: true };
  const out = {};
  if (e.text !== undefined && noteText(e.text) && noteText(e.text) !== noteText(m.text)) out.text = String(e.text).trim();
  if (e.deduct !== undefined && Number(e.deduct) !== deductOf(m)) out.deduct = Number(e.deduct);
  if (e.box) Object.assign(out, sendBox(e.box));             // the box was moved; at: the note itself was (grade_edit._note_place)
  if (e.at !== undefined) out.at = e.at;
  return Object.keys(out).length ? out : null;
}
const editedIndexes = (sub, d) => Object.keys((d && d.edits) || {}).map(Number).filter((i) => Number.isInteger(i))
  .sort((p, q) => p - q).filter((i) => editOf(sub, d, i));

// the edits for pointsAfterEdits: a note's new points, a removed note, a note of my own
export function draftEdits(sub, d) {
  const out = editedIndexes(sub, d).map((i) => {
    const e = editOf(sub, d, i);
    return e.remove ? { i, remove: true } : e.deduct !== undefined ? { i, deduct: e.deduct } : null;
  }).filter(Boolean);
  return out.concat(((d && d.adds) || []).map((x) => ({ add: true, part: x.part, deduct: Number(x.deduct) || 0 })));
}

// `marks` of POST api/review, as website/app.js movedMarks sends them: every changed mark with its box and `was` (where it
// was when the page was shown: the server refuses when the work changed since), then the notes of my own ("add")
export function markItems(sub, d) {
  const marks = sub.marks || [];
  const edited = editedIndexes(sub, d).map((i) => ({ i, ...sendBox(marks[i]), was: BOX.map((k) => marks[i][k]), ...editOf(sub, d, i) }));
  const added = ((d && d.adds) || []).map((x) => ({ add: true, page: x.page, x0: x.x0, y0: x.y0, x1: x.x1, y1: x.y1,
    text: String(x.text ?? "").trim(), part: x.part, deduct: Number(x.deduct) || 0 }));
  return edited.concat(added);
}

const feedbackOf = (sub, d) => (d && typeof d.feedback === "string" ? d.feedback : (sub.feedback ?? "") || "");
export const isChanged = (sub, d) => !!d && (!!d.handedChanged || markItems(sub, d).length > 0 || feedbackOf(sub, d) !== ((sub.feedback ?? "") || ""));

// An assignment whose Moodle grade is by what was handed in (coursePolicy): which questions of the rubric were, as
// website/app.js draft().handed has it (a work without the data: all of them). Any other assignment: null
export function handedOf(a, sub) {
  const rubric = (a && a.rubric) || [], got = sub && sub.submitted;
  if (!(a && a.coursePolicy)) return null;
  return rubric.map((_, i) => (Array.isArray(got) && got.length === rubric.length ? !!got[i] : true));
}

// the body of POST api/review: the points after the changes, the work's own comments, the feedback and the marks.
// `submitted` as website/app.js sends it: by submission, while the work has no course grade yet (nobody here changes it)
export function reviewBody(a, sub, d) {
  const handed = handedOf(a, sub);
  return {
    course: a.courseFolder, assignment: a.folder, number: sub.id,
    points: pointsAfterEdits(a, sub, draftEdits(sub, d)), comments: sub.comments || [], feedback: feedbackOf(sub, d),
    marks: markItems(sub, d),
    ...(d && d.handedChanged && d.handed ? { submitted: d.handed.slice() } : handed && sub.courseGrade == null ? { submitted: handed } : {}),
  };
}

// the answer saved fewer of the notes sent than it was sent: "old" (a server with no marks_moved), "short", or ""
export const marksShort = (sent, r) => (!sent ? "" : !r || r.marks_moved == null ? "old" : r.marks_moved < sent ? "short" : "");

// After a partial save (409, grade_edit.EditIncomplete: the places before the failed one were written): the body to
// save again, or null. `before` is the work the body was made from, `now` the work as the system has it now.
// The notes file is written at once, so its marks are either as they were (the same body again) or as this save
// left them (the same points, comments and feedback, and no marks: sending them again would add a note twice, and a
// removed note's place in the list now holds another one). Anything else (regraded, saved elsewhere): null.
const near = (m, b) => BOX.every((k) => Math.abs(Number(m[k]) - Number(b[k])) < 0.5);
const sameNums = (xs, ys) => xs.length === ys.length && xs.every((x, k) => Math.abs((Number(x) || 0) - (Number(ys[k]) || 0)) < 0.01);
export function resendBody(sent, before, now) {
  if (!sent || !before || !now) return null;
  const q = now.q || [];
  if (!sameNums(q, before.q || []) && !sameNums(q, sent.points || [])) return null;
  const old = before.marks || [], cur = now.marks || [], items = sent.marks || [];
  const same = (list) => list.length === cur.length
    && list.every((m, j) => Number(cur[j].page) === Number(m.page) && near(cur[j], m) && deductOf(cur[j]) === deductOf(m));
  if (same(old)) return sent;
  const byI = new Map(items.filter((x) => !x.add).map((x) => [x.i, x])), after = [];
  old.forEach((m, i) => {
    const it = byI.get(i);
    if (it && it.remove) return;
    after.push(it ? { page: m.page, x0: it.x0, y0: it.y0, x1: it.x1, y1: it.y1, deduct: it.deduct !== undefined ? it.deduct : m.deduct } : m);
  });
  items.filter((x) => x.add).forEach((x) => after.push(x));
  return same(after) ? { ...sent, marks: [] } : null;
}

// what a draft was made on: a work whose marks, points, grade, feedback or comments changed since is another work
export const subSig = (sub) => JSON.stringify([sub.q || [], sub.marks || [], sub.score ?? null, sub.feedback ?? null, sub.comments || []]);

// the grade of these points, as grading.compute_grade gives it (each point to half a point first, as the server does)
export function gradeFor(a, pts) {
  const rubric = (a && a.rubric) || [];
  const full = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0);
  if (!full) return 0;
  const sum = (pts || []).reduce((p, x) => p + Math.floor((Number(x) || 0) * 2 + 0.5) / 2, 0);
  return Math.floor((sum / full) * (Number(a.maxGrade) || 100) + 0.5);
}

// why nothing of this work can be saved from here ("" = something can): no rubric, being graded
export function baseBlock(a, sub) {
  const rubric = (a && a.rubric) || [];
  if (a && a.noRubric) return a.feedbackOnly ? a.noRubric : `אין ציונים בלי מכוון: ${a.noRubric}`;
  if (!rubric.length) return "למטלה אין מכוון עם ניקוד לכל סעיף, ולכן אין כאן ניקוד לשמור.";
  if (sub.status === "grading") return "העבודה נבדקת עכשיו במחשב הזה. אפשר לשמור אחרי שהבדיקה שלה מסתיימת.";
  return "";
}
// the work has no points per question yet: its grading failed or never finished ("המערכת התלבטה")
export const noPoints = (a, sub) => {
  const q = sub.q || [];
  return sub.score == null || q.length !== ((a && a.rubric) || []).length || q.some((x) => !Number.isFinite(Number(x)));
};
export const FIRST_FIRST = "לעבודה הזו עוד אין ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה): קודם נותנים לה ציון ראשון, בטופס שבצד.";
// why a note's change can't be saved from here ("" = it can): the blocks above, no points to start from, over the rubric
export function saveBlock(a, sub, pts) {
  const rubric = (a && a.rubric) || [];
  const base = baseBlock(a, sub);
  if (base) return base;
  if (noPoints(a, sub)) return FIRST_FIRST;
  const over = rubric.map((r, i) => ({ r, p: Number((pts || [])[i]) || 0 })).filter((x) => x.p > Number(x.r.points));
  return over.length ? `הניקוד עובר את המכוון: ${over.map((x) => `הניקוד של ${x.r.label} (${x.p}) עובר את המכוון (${x.r.points})`).join("; ")}. `
    + "כנראה העבודה נבדקה לפי חלוקה אחרת של הניקוד; נותנים לה ניקוד מחדש בבדיקה הידנית באתר הנוכחי." : "";
}

// A save the server wrote only partly (409, grade_edit.EditIncomplete): `updated` names the places written, in order
// (database, marked_pdf, notes, grades_csv, moodle_table, stats_db). With grades_csv among them the grade that goes
// to Moodle is saved: Grades by <name>.csv, from which the table for Moodle is built again at the latest by the upload
export const GRADE_TARGET = "grades_csv";
export const partialSaved = (data) => !!data && Array.isArray(data.updated) && data.updated.includes(GRADE_TARGET);
export const partialTitle = (saved) => (saved ? "נשמר חלקית: הציון נשמר, וממנו הוא יעלה למודל. חלק מהמקומות האחרים עוד לא עודכנו."
  : "נשמר חלקית: הציון עוד לא נשמר.");

// The keys "<assignment id>:<work id>" of `obj` whose work is no longer in the state (it left the folder, or its
// assignment did): a draft or a retry of it can never be saved, and would hold the page as "not saved" for ever
export function goneKeys(state, obj) {
  const live = new Set();
  ((state && state.assignments) || []).forEach((a) => subsOf(a).forEach((s) => live.add(`${a.id}:${s.id}`)));
  return Object.keys(obj || {}).filter((k) => !live.has(k));
}
// the same for what is kept per assignment (a key draft)
export const goneAssignments = (state, obj) => {
  const live = new Set(((state && state.assignments) || []).map((a) => String(a.id)));
  return Object.keys(obj || {}).filter((k) => !live.has(k));
};
