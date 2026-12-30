// One graded work, the words every screen says about it: its key in S, its pages, its points, the list's filters.
import * as NM from "../model/index.js";
import { S } from "../core/state.js";

// why the grading asked for a person (website/app.js REVIEW_KIND, the titles)
const REVIEW_KIND = {
  missing_question: "חסר תרגיל או סעיף", missing_page: "חסר עמוד", other_assignment: "הגשה של מטלה אחרת",
  unreadable_file: "עמוד שאי אפשר לקרוא", unreadable: "כתב יד לא קריא", missing: "חסרים עמודים או שאלות",
  uncertain: "ניקוד לא ודאי", format: "לא לפי כללי ההגשה", failed: "הבדיקה האוטומטית נכשלה", other: "מקרה מיוחד אחר",
};
export const kindTitle = (s) => REVIEW_KIND[s.reviewKind] || REVIEW_KIND.other;
export const rvOf = (A) => (S.rv[A.id] ||= { filter: "all", q: "", show: 30, sel: {}, finished: false });
export const selSet = (V) => new Set(Object.keys(V.sel).filter((k) => V.sel[k]));
export const seenSet = (A) => (S.reviewed && S.reviewed.aid === A.id ? S.reviewed.mine : new Set());
// what the server says of "עברתי" (GET and POST api/new/reviewed) as S keeps it. sections: {work: [labels]} of the works
// that are not finished; null: a system that does not keep them
export const reviewedOf = (A, r) => ({ aid: A.id, sig: NM.gradedSig(A), mine: new Set(r.mine || []), sections: r.sections || null, loading: false, error: "" });
export const visibleWorks = (A) => {
  const V = rvOf(A);
  return NM.filterWorks(NM.reviewable(A), { filter: V.filter, query: V.q, seen: seenSet(A), sel: selSet(V) });
};
export const maxOf = (A) => Number(A.maxGrade) || 100;
// a person saved the work. Not "שינית": who saved it is recorded as this computer's user ("PC (DESKTOP-…)", moodle/lock.me),
// not as the team name, so the page can't tell my save from a teammate's; the title says who
export const editedTitle = (s) => (s.reviewedBy ? `נשמרה בידי ${s.reviewedBy}` : "נשמרה בידי אדם");
export const workKey = (aid, id) => `${aid}:${id}`;

// notes' points (a deduct, a note of my own) only where the system knows them (see loadReviewed)
export const canPoints = () => S.newApi === true;
export const boxStyle = (b) => `left:${b.x0 / 10}%;top:${b.y0 / 10}%;width:${(b.x1 - b.x0) / 10}%;height:${(b.y1 - b.y0) / 10}%`;  // website/app.js
export const pagesFrom = (r) => ({ n: r.pages || 0, sizes: r.sizes || [], v: r.v || "" });  // website/app.js
export const pagesQ = (A, id) => ({ course: A.courseFolder, assignment: A.folder, number: id });
