// The permissions page: the people, the card of one of them, and the bodies of POST api/access.
import { ROLE_NAMES } from "./people.js";

// ---------- the "הרשאות" page: website/access.js in /new's look, the same calls and bodies (GET/POST api/access,
// POST api/courses). The server decides everything (dashboard/permissions.py, moodle/access.py); what it refuses,
// does not happen. data: GET api/access {people, log, courses, roles, full}; me: BodekAuth.me() ----------
// the page, in the menu, only for whom the server lets in (permissions.MANAGE): the admin, a course manager
export const accManages = (me) => !!me && (me.role === "admin" || me.manages === true);
export const ACC_OFFERED = ["editor", "manager", "admin"];  // "viewer" stays on the server, and the page does not offer it
export const ACC_ROLE_TEXT = {
  editor: "עובד בקורסים שלו: משיכה, מחוון, בדיקה, דוחות והחזרה. לא נותן הרשאות.",
  manager: "כמו בודק, וגם מוסיף ומסיר בודקים בקורסים שלו.",
  admin: "הכול, בכל הקורסים: קורס חדש, מנהלי קורס, והמסך הזה כולו.",
  viewer: "רק מסתכל. תפקיד ישן: אפשר להחליף אותו בלחיצה.",
};
export const ACC_ACTIONS = { init: "הקמה", add: "נוסף", change: "שונה", remove: "הוסר", transfer: "האדמין הועבר", forget_account: "חשבון אופס", first_sign_in: "כניסה ראשונה" };
const ACC_ORDER = { admin: 0, manager: 1, editor: 2, viewer: 3 };
export const accPeople = (data) => [...((data && data.people) || [])].sort((a, b) => ACC_ORDER[a.role] - ACC_ORDER[b.role]);
// one person's card: what it shows and offers (access.js person). full: the admin's view; a course manager sees only
// the graders of their courses, and a grader of every course ("fixed") only as it is
export function accCard(p, data, me) {
  const full = !!(data && data.full), mine = !!me && p.email === me.email, fixed = !full && !!p.allCourses;
  return {
    full, mine, fixed, all: !p.courses || !!p.allCourses, name: p.name || p.email.split("@")[0],
    rename: full || !p.elsewhere, roles: full, courses: p.role !== "admin" && !fixed,
    transfer: full && !mine && p.role !== "admin", forget: full && !!p.signedIn,
    out: fixed ? "" : !full && p.elsewhere ? "leave" : "remove",
  };
}
export const accToggled = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
// the bodies of POST api/access, as access.js sends them
export const accBody = {
  role: (email, role) => ({ action: "change", email, role }),
  courses: (email, courses) => ({ action: "change", email, courses }),
  rename: (email, name) => ({ action: "change", email, name }),
  remove: (email) => ({ action: "remove", email }),
  forget: (email) => ({ action: "forget", email }),
  transfer: (email) => ({ action: "transfer", email }),
  leave: (email) => ({ action: "change", email, courses: [] }),  // a course manager takes a grader off their own courses
};
// a click on a course chip of a card ("" = all courses): {body}, or {leave} (the last of a manager's courses of a
// grader who has others), or {error}
export function accCourseClick(p, value, full) {
  const next = value === "" ? null : p.courses && !p.allCourses ? accToggled(p.courses, value) : [value];
  if (next && !next.length) {
    if (!full && p.elsewhere) return { leave: true };
    return { error: full ? "צריך לפחות קורס אחד. כדי לתת את כולם לוחצים על \"כל הקורסים\"." : "זה הקורס האחרון שלו. כדי להוציא אותו לוחצים על \"הסר מהמערכת\"." };
  }
  return { body: accBody.courses(p.email, next) };
}
// what to ask before a role is changed, in order (access.js): each "no" stops it. [] when nothing changes: no asking
export function accRoleAsks(p, value, mine, name) {
  if (value === p.role) return null;
  const asks = [];
  if (value === "admin") asks.push(`להפוך את ${name} לאדמין? אדמין רואה ועושה הכול בכל הקורסים, ויכול לשנות הרשאות, גם את שלך.`);
  if (value === "manager" && !p.courses) asks.push(`${name} יהיה מנהל של כל הקורסים. אפשר לבחור לו קורסים מסוימים בכרטיס שלו. להמשיך?`);
  if (mine) asks.push("לשנות את התפקיד של עצמך? אחרי השינוי לא תוכל לחזור למסך הזה כאדמין, ורק אדמין אחר יוכל להחזיר אותך.");
  return asks;
}
export const accAsk = {
  remove: (name) => `להסיר את ${name} מהמערכת? הכניסה שלו תיחסם מיד. אפשר להוסיף אותו שוב בכל רגע.`,
  forget: (name) => `לאפס את החשבון של ${name}? עושים את זה רק כשהכתובת עברה לחשבון Google אחר. הכניסה הבאה מהכתובת הזו תירשם כחשבון שלו.`,
  transfer: (name) => `להעביר את האדמין אל ${name}?\nאחרי ההעברה ${name} יהיה האדמין, ואתה תהיה בודק תרגילים. רק האדמין החדש יוכל להחזיר לך את התפקיד.`,
  leave: (name) => `להוריד את ${name} מהקורסים שלך? בקורס האחר שלו הוא נשאר.`,
};
// "הוסף" (access.js add): {body}, {error}, or null with no email typed
export function accAddBody(draft, data) {
  const full = !!data.full, cs = data.courses || [];
  if (!String(draft.email || "").trim()) return null;
  const body = { action: "add", email: draft.email.trim(), name: String(draft.name || "").trim(), role: full ? draft.role : "editor" };
  if (body.role !== "admin") {
    const picked = cs.filter((c) => (draft.courses || []).includes(c));
    if (picked.length) body.courses = picked;
    else if (!full) {
      if (cs.length !== 1) return { error: "צריך לבחור לפחות קורס אחד." };
      body.courses = cs;
    }
  }
  return { body };
}
// "צור קורס" (access.js addCourse): POST api/courses
// period: the year and semester being viewed, {year, semester}: the course opens there (POST api/courses takes both)
export function accCourseBody(c, period) {
  const body = { name: String(c.name || "").trim(), title: String(c.title || "").trim() };
  if (period && period.year && period.semester) { body.year = period.year; body.semester = period.semester; }
  if (String(c.manager || "").trim()) body.manager = c.manager.trim();
  return body;
}

// a row of the admin's log: the role it moved from and to, or the role given on "add"
export const accLogRole = (e) => (e.from && e.to && e.from !== e.to ? `${ROLE_NAMES[e.from]} ← ${ROLE_NAMES[e.to]}`
  : e.to && e.action === "add" ? ROLE_NAMES[e.to] : "");
