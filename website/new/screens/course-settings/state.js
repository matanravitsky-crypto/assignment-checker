// The form of a course's settings, S.csEdit[folder]: reading it, and what is not saved in it.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, when } from "../../core/html.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { course, S } from "../../core/state.js";

// the course settings page: the two lines it says on both tabs and under "לפי החלק שהוגש" (the plan's Task 10, verbatim)
export const CS_SCOPE = "ההגדרות חלות על כל עבודה שנבדקת מעכשיו בקורס הזה. עבודות שכבר נבדקו לא משתנות עד שבודקים אותן שוב. הציון במודל לפי ההגדרה נכנס בהעלאה הבאה.";

// ---------- הגדרות הקורס ו"במילים שלי" ----------
// One form per course folder (S.csEdit), on both tabs, saved whole by "שמור" (POST api/new/course-settings): the
// server writes it as my file in the course's "Course settings" folder and answers with what is in effect now
// (moodle/course_settings.read: the newest file wins). Before a save the page asks again, and someone else's save since
// the form was read stops it (E.conflict) until the person chooses. An unsaved form holds the page like an open note.
export const CS_ROUTES = ["course-settings", "course-free"];
export const CS_FIRST = "קודם שומרים או מבטלים את השינויים בהגדרות הקורס.";
export const LEARN_FIRST = "קודם מוסיפים או מבטלים את הכלל הפתוח.";
// grading reads the course settings once, when a run starts (grading.load_context before its loop)
export const SAVED_NEXT = "בדיקה שכבר רצה, כאן או אצל מישהו אחר בצוות, ממשיכה עם ההגדרות שהיו כשהתחילה. החדשות חלות מהבדיקה הבאה.";
export const SAVED = `ההגדרות נשמרו. ${SAVED_NEXT}`;
export const courseFolder = () => { const c = course(); return c ? c.folder || ((c.assignments || [])[0] || {}).courseFolder || null : null; };
export const csOf = (folder = courseFolder()) => (folder ? S.csEdit[folder] || null : null);
export const csOpenRule = (E) => !!E && (E.adding || E.editI != null);
// what leaving or reloading the page would lose: a save under way, a form not saved, a rule typed and not added
export const csDirtyOf = (E) => !!E && !!E.draft && (E.busy || NM.csDirty(E.draft, E.base)
  || (E.adding && E.newText.trim() !== "") || (E.editI != null && E.editText !== (E.draft.learned[E.editI] || {}).text));
export const csDirtyAny = () => Object.values(S.csEdit).some(csDirtyOf);
export const csFresh = (r) => ({ base: r, draft: NM.csDraft(r), busy: false, error: "", notice: "", conflict: null, adding: false, newText: "", editI: null, editText: "" });
// GET course-settings says which assignments keep their own Moodle policy; the save's answer doesn't, so it is kept apart
export const csKeepOwn = (folder, r) => { S.csOwn[folder] = r && Array.isArray(r.ownPolicy) ? r.ownPolicy : null; };
// coming to the page from elsewhere reads the settings again (another computer's save doesn't reload the state)
export const csForget = () => {
  Object.keys(S.csEdit).forEach((k) => { const E = S.csEdit[k]; if (!E.loading && !csDirtyOf(E)) delete S.csEdit[k]; });
  Object.keys(S.lrn).forEach((k) => { if (!S.lrn[k].loading && !S.lrn[k].busy) delete S.lrn[k]; });
  Object.keys(S.undReady).forEach((k) => { if (!S.undReady[k].loading) delete S.undReady[k]; });  // installed or signed in meanwhile
};
export function csLoad(folder) {
  S.csEdit[folder] = { loading: true };
  NA.courseSettings(folder).then((r) => { S.csEdit[folder] = csFresh(r); S.cset[folder] = { data: r }; csKeepOwn(folder, r); },
    (e) => { S.csEdit[folder] = { loadError: NA.describeError(e) }; })
    .then(() => { if (CS_ROUTES.includes(route())) render(); });
}
export const csChanged = (E) => { E.error = ""; E.notice = ""; };
export const numOf = (v) => (String(v).trim() === "" || !Number.isFinite(Number(v)) ? null : Number(v));
export const nums = (v) => `<span class="num">${esc(v)}</span>`;
// "21/12 16:42" stays in that order inside a Hebrew sentence (two numbers in a row flip there)
export const whenLtr = (at) => `\u2066${when(at)}\u2069`;
