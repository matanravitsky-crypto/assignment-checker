// What the team writes about one assignment in its own words, and its flexibility in points (dashboard/new_guidance.py).

export const GUIDE_LEVELS = [["", "כמו בקורס", "לפי הגדרות הקורס"], ["lenient", "מקל", "נקודה פחות בכל ניכוי"], ["normal", "רגיל", "עמודת רגיל של המכוון"],
  ["strict", "מחמיר", "נקודה יותר בכל ניכוי"]];
const clean = (g) => ({ text: String((g && g.text) || "").trim(), level: String((g && g.level) || "") });
// the draft of this browser differs from what is saved
export const guideDirty = (saved, draft) => !!draft && JSON.stringify(clean(saved)) !== JSON.stringify(clean({ ...saved, ...draft }));
// the body of POST api/new/rubric/guidance: `at` is what this page read, so someone else's save is told and not replaced
export const guideBody = (A, saved, draft) => ({ course: A.courseFolder, assignment: A.folder, ...clean({ ...saved, ...draft }), at: (saved && saved.at) || null });
// after the save: what happens to the assignment's grading skill
export const guideSaved = (skill) => ({
  building: "ההנחיות נשמרו. הסקיל של המטלה נבנה איתן עכשיו.",
  later: 'ההנחיות נשמרו. הסקיל של המטלה עוד בלי ההנחיות: "לבנות שוב" כשהפעולה שרצה נגמרת.',
}[skill] || "ההנחיות נשמרו. המכוון והבדיקה הולכים לפיהן.");
