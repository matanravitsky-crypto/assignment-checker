// An assignment as GET /api/state gives it: its counts, where each of the four stages stands, and which one a course is at.

const GRADED = ["graded", "returned"];
export const isGraded = (s) => GRADED.includes(s.status);
export const subsOf = (a) => (a && Array.isArray(a.subs) ? a.subs : []);
export const flagged = (s) => typeof s.reviewKind === "string" && s.reviewKind !== "";
// waits for a person: a kind from the grading, and nobody saved it since (the current site's queue: !approved && review)
export const needsPerson = (s) => flagged(s) && !s.approved;

export const countsOf = (a) => {
  const subs = subsOf(a);
  return {
    pulled: subs.length,
    graded: subs.filter(isGraded).length,
    review: subs.filter(needsPerson).length,
    approved: subs.filter((s) => s.approved).length,
    returned: subs.filter((s) => s.status === "returned").length,
  };
};

// the points per question alone ("פרטי המטלה"), with no rubric behind them: no criteria, no deductions, no PDF, no key.
// Grading takes them, so the server's noRubric is ""; the rubric stage is not done yet, unless works were graded so
export const POINTS_ONLY = "יש רק ניקוד לכל סעיף, עוד אין מחוון.";
export const pointsOnly = (a) => !!a && !a.noRubric && !a.officialKey && !(a.rubricFile && a.rubricFile.pdf) && (a.rubric || []).length > 0
  && !(a.feedbackOnly && a.rubricFile && a.rubricFile.md)   // a rubric of comments may be the text of Rubric.md alone
  && a.rubric.every((q) => !q.criteria && !(q.deductions || []).length);

// each stage: "done" | "now" | "wait"
export const stageOf = (a) => {
  if (!a || a.empty) return { pull: "now", rubric: "wait", grade: "wait", review: "wait" };
  const c = countsOf(a);
  const pull = c.pulled > 0 ? "done" : "now";
  // noRubric is a reason string, "" when the rubric (or the official key) gives the points; it can exist before any pull
  const rubric = a.noRubric || (pointsOnly(a) && !c.graded) ? "now" : "done";
  const grade = c.pulled === 0 || (rubric !== "done" && c.graded === 0) ? "wait" : c.graded === c.pulled ? "done" : "now";
  // works that need a person count even when they were never graded (failed, unreadable)
  const review = c.review > 0 || c.graded > c.returned ? "now" : c.graded > 0 ? "done" : "wait";
  return { pull, rubric, grade, review };
};

// an assignment is finished when every stage is: works pulled since the last return open it again
export const finished = (a) => !!a && !a.empty && Object.values(stageOf(a)).every((x) => x === "done");
// a course's assignments that have works in their folder
export const pulledOf = (list) => (list || []).filter((a) => !a.empty && countsOf(a).pulled > 0);
// the assignment a course is "at": the first pulled one not finished yet, else the last pulled, else the first slot
export const currentOf = (list) => {
  const real = pulledOf(list);
  return real.find((a) => !finished(a)) || real[real.length - 1] || (list || [])[0] || null;
};
