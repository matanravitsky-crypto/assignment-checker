// What the person signed in may do and see (GET api/auth, dashboard/permissions.py), and which permission every button needs.
// A new button (data-act) is added to ACT_THING here.
import { EDIT_NOT_ADMIN } from "./course-edit.js";
import { courseName } from "./courses.js";

// Only so that nobody clicks a button the server will refuse, as website/access.js hides the current site's: the
// server is the gate (dashboard/permissions.py), and its refusal is shown when it comes anyway. me: {role, can: [...]}
// of the person signed in; null on a system with no permissions list: everything, as before.
// Each thing on the screen → the action it needs (moodle/access.py EDITOR_CAN), and what it says when it is not theirs
const ASK_FOR_IT = "אפשר לבקש אותה מהאדמין או ממנהל הקורס.";
export const MAY = {
  pull: ["pull", "אין לך הרשאה למשוך הגשות."],
  grade: ["grade", "אין לך הרשאה להריץ בדיקה או לקחת עבודות."],
  upload: ["return", "אין לך הרשאה להעלות למודל."],
  key: ["rubric", "אין לך הרשאה לשנות את מכוון המרצה."],
  settings: ["rubric", "אין לך הרשאה לשמור את הגדרות הקורס."],
  review: ["review", "אין לך הרשאה לשנות ציונים והערות או לסמן \"עברתי\"."],
  reports: ["reports", "אין לך הרשאה להפיק דוח."],
  // the integrity fix (POST api/integrity/fix, ADMIN on the server): no action of the list gives it, only the admin role
  // and "הוספה" (POST api/course, ADMIN on the server too): a year, a course or assignments
  material: ["rubric", "אין לך הרשאה לשנות את פרטי המטלה או את החומרים שלה."],
  build: ["rubric", "אין לך הרשאה לבנות מכוון."],
  admin: [null, "רק האדמין יכול לעשות את זה: לתקן את שלמות הנתונים, או לפתוח שנה, קורס ומטלות."],
};
// what a viewer may see (moodle/access.allows "sees:<what>", website/access.js sees): no list (me null) and the admin
// see all; nobody sees outside their courses; then /api/auth's `sees`, which the server already worked out by role
// (a manager or an editor sees everything in their courses, a viewer "progress" plus what the admin opened)
export function sees(me, what, course) {
  if (!me || me.role === "admin") return true;
  // the list holds course NAMES, valid in every semester; a course here is its id or its name (access.allows)
  if (course != null && Array.isArray(me.courses) && !me.courses.includes(courseName(course))) return false;
  if (!Array.isArray(me.sees)) return me.role === "manager" || me.role === "editor" || what === "progress";
  return me.sees.includes(what);
}
// the review page of a person who does not see the works and grades of the course: this one line, and no call for them
export const NO_WORKS = `אין לך הרשאה לראות את העבודות והציונים בקורס הזה, אז אין כאן מה לסקור. ${ASK_FOR_IT}`;
// "" when `thing` is theirs, else the one line that says why not
export function denied(me, thing) {
  const m = MAY[thing];
  if (!me || !m || me.role === "admin") return "";
  if (m[0] === null) return m[1];  // the admin's alone: there is nobody to ask for it but the admin
  if (Array.isArray(me.can) && me.can.includes(m[0])) return "";
  return `${m[1]} ${ASK_FOR_IT}`;
}
// true when there is no permissions list on the system (me null) or the person is the admin (the integrity fix is theirs)
export const admin = (me) => !me || me.role === "admin";

// the buttons (data-act) of each thing: a page drawn with one of them disables it, with the line as its title
export const ACT_THING = {};
for (const [thing, acts] of Object.entries({
  pull: ["pull-take", "pull-release", "pull-pick", "pull-go", "pull-full", "pull-script-go", "pull-script-copy", "pull-script-cancel",
    "moodle-count", "moodle-count-go", "moodle-count-copy"],
  grade: ["grade-go", "grade-tile", "grade-picked", "grade-stop", "regrade-one", "regrade-queue", "regrade-queue-yes", "regrade-queue-no", "claim-next", "release-mine", "copying-go", "open-folder-assignment", "open-folder-inbox", "open-folder-upload", "ready-install", "ready-install-yes", "ready-login", "ready-login-again"],
  upload: ["upload-open", "send-prepare", "send-confirm", "send-dry", "send-resume", "send-stop", "send-script-go", "send-script-copy", "verify-go",
    "grades-flow", "grades-confirm"],
  key: ["key-save", "key-remove", "ref-edit", "ref-save", "ref-restore"],
  settings: ["cs-save", "cs-force", "free-understand", "free-apply"],
  material: ["details-save", "details-add-q", "details-del-q", "details-ack-yes", "details-ack-no", "details-reset",
    "material-sheet", "material-solution"],
  admin: ["integrity-fix", "integrity-fix-yes", "courses-edit", "course-edit-open", "course-edit-go"],
  // every action of the rubric screen whose route is can:rubric (dashboard/permissions.py); moving around the screen is not one
  build: ["rb-build", "rb-resume", "rb-stop", "rb-approve", "rb-approve-asis", "rb-calibrate", "rb-discard", "rb-import", "rb-open",
    "rb-publish", "rb-step", "tb-save", "tb-render", "dl-add", "dl-save", "dl-more", "dl-edit", "dl-remove", "guide-level", "guide-save", "imp-save", "rm-apply", "rm-del", "rm-round",
    "sm-run", "sm-stop", "tex-check", "tex-install"],
  reports: ["report-open"],
  review: ["place", "note-edit", "note-save", "note-del", "note-drop", "notes-drop", "note-unmove", "note-auto", "rv-handed", "rv-handed-save", "rv-handed-undo", "fb-save", "fg-save", "fg-zero", "fg-handed", "resave", "wk-done", "wk-undone", "sec-next", "sec-unmark",
    "rm-add", "sm-remark", "rm-flush"],             // a remark on the rubric: POST api/new/rubric/remark is can:review, like a grade edit
})) acts.forEach((a) => { ACT_THING[a] = thing; });
const EDIT_ACTS = ["courses-edit", "course-edit-open", "course-edit-go"];   // their reason is the one of the design, not the general admin line
// the readiness buttons (install Claude Code, sign in) are the grading page's, and also the rubric page's start panel: a person
// who may build but not grade may press them there (the server lets any staff member: dashboard/permissions.py)
const ALSO_THING = { "ready-install": "build", "ready-install-yes": "build", "ready-login": "build", "ready-login-again": "build" };
export const actDenied = (me, act) => {
  let why = ACT_THING[act] ? denied(me, ACT_THING[act]) : "";
  if (why && ALSO_THING[act] && !denied(me, ALSO_THING[act])) why = "";
  return why && EDIT_ACTS.includes(act) ? EDIT_NOT_ADMIN : why;
};
