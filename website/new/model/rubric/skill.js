// The grading skill of an assignment: is it behind the rubric, and publishing it.

// what changed since the skill was built, as files a person knows: the course's settings are the one file with a name of their own
export const skillChange = (c) => (c === "Course settings.json" ? "הגדרות הקורס" : String(c));
// one line on the screen: published and up to date, behind (which files), none yet, or why it cannot be read
export function skillLine(s) {
  if (!s) return "";
  if (s.error) return `הסקיל לא נקרא: ${s.error}`;
  const names = s.names || [], behind = s.behind || {};
  if (!names.length) return s.canPublish ? "עוד אין סקיל בדיקה למטלה הזו" : "עוד אין סקיל בדיקה למטלה הזו (אפשר לבנות אחרי שיש מחוון שנמסר ומזהה במודל)";
  const lagging = names.filter((n) => (behind[n] || []).length);
  if (!lagging.length) return `סקיל הבדיקה ${names.join(", ")} פורסם ומעודכן`;
  return `הסקיל מאחור: ${[...new Set(lagging.flatMap((n) => behind[n]))].map(skillChange).join(", ")}`;
}
// after a course-settings save: the skills of the course that do not have the saved settings yet (the save's `skillsBehind`)
export const skillsBehindLine = (list) => `הסקילים של ${list.length === 1 ? "מטלה אחת" : `${list.length} מטלות`} עוד לא מכירים את ההגדרות שנשמרו: הם נבנים מחדש במסך המחוון של המטלה (לבנות שוב).`;
// before the approve click: a FIRST publish writes the team's standard grading options into the assignment's details; one that
// already has a skill keeps its rules (assignment_skill.build / standard_options)
export const SKILL_FIRST = "הסקיל של המטלה הזו עוד לא פורסם. הפרסום הראשון כותב לפרטי המטלה את אפשרויות הבדיקה הרגילות של הצוות: הערות שלמות במקומן, בדיקה ידנית רק כשהספק בניקוד גדול, עמוד ארוך אחד לא נבדק, ועוד.";
export const SKILL_KEEPS = "למטלה הזו כבר יש סקיל מפורסם: הוא נבנה מחדש עם אותם כללי בדיקה, בלי לשנות אותם.";
export const publishNote = (s) => (s && s.published ? SKILL_KEEPS : SKILL_FIRST);
// the button of the approved phase: the first build of the skill is "פרסום הסקיל" and asks a yes that says it writes the standard options;
// a rebuild is "לבנות שוב" and asks nothing (it keeps the assignment's rules)
export const publishLabel = (s) => (s && s.published ? "לבנות שוב" : "פרסום הסקיל");
export const publishAsk = (s) => (s && s.published ? "" : `${SKILL_FIRST}\n\nלפרסם את הסקיל של המטלה?`);
// the delivered phase: the line says where the skill stands, and that it is built by the approval
export const SKILL_AT_APPROVAL = "יתעדכן באישור";
// why the last approve or publish of this computer did not leave a skill, or "": the approval itself stands (approve's `skill.error`), the
// build's own refusal is the publish job's error
export function skillFailure(r) {
  const j = r && r.job;
  if (!j || j.running) return "";
  if (j.kind === "publish") return j.error || "";
  if (j.kind === "approve" && !j.error && j.result && j.result.skill && j.result.skill.error) return j.result.skill.error;
  return "";
}
