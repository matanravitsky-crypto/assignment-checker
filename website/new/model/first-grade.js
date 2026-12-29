// The first grade of a work that has no points per question yet.
import { baseBlock, handedOf, noPoints, subSig } from "./review.js";

// the first-grade form shows: a rubric with points, the work not being graded now, and no points per question yet
export const firstGrade = (a, sub) => !!a && !!sub && !baseBlock(a, sub) && noPoints(a, sub);
// the form as website/app.js draft() starts it: a work with no grade starts from the rubric's points (the person takes
// off), one with a grade from its own points (0 where it has none); its comments, mistakes and feedback; what was
// handed in under a course policy (handedOf). base: the work it was made on (subSig)
export function firstDraft(a, sub) {
  const rubric = (a && a.rubric) || [], fresh = sub.score == null, q = sub.q || [];
  return {
    base: subSig(sub),
    points: rubric.map((r, i) => (fresh ? Number(r.points) || 0 : Number.isFinite(Number(q[i])) && q[i] != null ? Number(q[i]) : 0)),
    comments: rubric.map((_, i) => String((sub.comments || [])[i] || "")),
    mistakes: rubric.map((_, i) => (Array.isArray((sub.mistakes || [])[i]) ? [...sub.mistakes[i]] : [])),
    feedback: String(sub.feedback || ""),
    handed: handedOf(a, sub),
    handedChanged: false,
  };
}
// a number typed for a question: half points, from 0 to its points (the stepper of website/app.js); "" or not a number: null
export function halfPoint(v, max) {
  const t = String(v ?? "").trim(), x = t === "" ? NaN : Number(t);
  if (!Number.isFinite(x)) return null;
  return Math.min(Number(max) || 0, Math.max(0, Math.round(x * 2) / 2));
}
// why the form can't be sent ("" = it can): a question with no number, or one outside 0 to its points
export function firstCheck(a, d) {
  for (const [i, q] of ((a && a.rubric) || []).entries()) {
    const p = d.points[i];
    if (typeof p !== "number" || !Number.isFinite(p)) return a.feedbackOnly ? `עוד לא נבחר מצב ל${q.label}.` : `חסר ניקוד ל${q.label}.`;
    if (p < 0 || p > Number(q.points)) return `הניקוד של ${q.label} צריך להיות בין 0 ל-${q.points}.`;
  }
  return "";
}
// the body of POST api/review for a first grade, as website/app.js saveReview sends it: points, comments, feedback,
// mistakes, reason, marks (none moved), and `submitted` when the person changed what was handed in or the work has no
// course grade yet (a failed work: the first grade is a person's)
export function firstBody(a, sub, d) {
  return {
    course: a.courseFolder, assignment: a.folder, number: sub.id,
    points: d.points.map(Number), comments: d.comments.slice(), feedback: d.feedback,
    mistakes: d.mistakes.map((m) => m.slice()), reason: "", marks: [],
    ...(a.coursePolicy && d.handed && (d.handedChanged || sub.courseGrade == null) ? { submitted: d.handed.slice() } : {}),
  };
}
// the form differs from how it started on this work
export const firstDirty = (a, sub, d) => {
  if (!d) return false;
  const pick = (x) => JSON.stringify([x.points, x.comments, x.feedback, x.handed]);
  return pick(d) !== pick(firstDraft(a, sub));
};
// "הגשה לא תקינה: ציון 0" (website/app.js data-rv-zero-all): 0 in every question, no mistakes, nothing handed in
export const firstZero = (d) => ({ ...d, points: d.points.map(() => 0), mistakes: d.mistakes.map(() => []),
  ...(d.handed ? { handed: d.handed.map(() => false), handedChanged: true } : {}) });
// the questions of a course policy, grouped (website/app.js courseGroups): {name, at: indexes of the rubric}
export const courseGroups = (a) => {
  const out = [];
  ((a && a.coursePolicy && a.coursePolicy.groups) || []).forEach((g, i) => {
    let x = out.find((y) => y.name === g);
    if (!x) out.push(x = { name: g, at: [] });
    x.at.push(i);
  });
  return out;
};
// a question pressed in "מה הוגש" (website/app.js data-rv-handed): "all" hands in everything, a group index flips it
export function handedSet(a, d, which) {
  if (!d.handed) return d;
  let handed;
  if (which === "all") handed = d.handed.map(() => true);
  else {
    const g = courseGroups(a)[Number(which)];
    if (!g) return d;
    const to = !g.at.some((i) => d.handed[i]);
    handed = d.handed.slice();
    g.at.forEach((i) => { handed[i] = to; });
  }
  return { ...d, handed, handedChanged: true };
}
// "מה הוגש" on a graded work: the draft with what was handed in seeded from the work when it has none yet, then the
// question pressed (handedSet). An assignment with no course policy: the draft as it was
export function reviewHanded(a, sub, d, which) {
  if (d && d.handed) return handedSet(a, d, which);
  const handed = handedOf(a, sub);
  return handed ? handedSet(a, { ...d, handed }, which) : d;
}
// the grade that goes to Moodle under a course policy, as website/app.js courseOf (moodle/grades.course_grade): each
// question an equal part, whole when any of its parts was handed in ("any") or by the share handed in ("share").
// null: Moodle gets the rubric's grade
export function courseOf(a, sub, d) {
  if (!(a && a.coursePolicy) || !d.handed) return null;
  if (!d.handedChanged && sub.courseGrade != null) return sub.courseGrade;
  if (sub.courseWhy) return 0;
  const groups = courseGroups(a), any = a.coursePolicy.perQuestion === "any", max = a.maxGrade || 100;
  if (!groups.length) return 0;
  const total = groups.reduce((acc, g) => {
    const n = g.at.filter((i) => d.handed[i]).length;
    return acc + (max / groups.length) * (any ? (n ? 1 : 0) : n / g.at.length);
  }, 0);
  return Math.floor(total + 0.5 + 1e-9);
}
