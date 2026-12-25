// The return to Moodle: the scope, the prepared batch in words, the progress, and what Moodle's page may ask for.
import { plural } from "./text.js";

export function uploadNumbers(subs, scope, seen, sel) {
  seen = seen || new Set(); sel = sel || new Set();
  return subs.filter((s) => s.status === "graded")
    .filter((s) => scope === "all" || (scope === "seen" && seen.has(s.id)) || (scope === "sel" && sel.has(s.id)))
    .map((s) => s.id);
}

// the return (website/app.js sendPanelHTML, startLocalSend, followSend).
// The system uploads every marked work that is new or changed since its last upload (moodle/send.prepare_batch): a
// part of them ("רק מה שעברתי", "רק מה שסימנתי") waits for a decision about Moodle, and nothing is prepared for it
export const uploadScopeOk = (scope) => scope === "all";
export const numList = (items, max = 20) => (items.length > max ? `${items.slice(0, max).join(", ")} ועוד ${items.length - max}` : items.join(", "));
// the prepared batch in one line, and each ZIP's size
export const batchLine = (b) => `${plural(b.files, "קובץ אחד", "קבצים")} של ${plural(b.students, "סטודנט אחד", "סטודנטים")}, ${b.zips.length === 1 ? "בקובץ ZIP אחד" : `ב-${b.zips.length} קובצי ZIP`}`
  + (b.grades ? `, ואחריהם ${plural(b.grades, "ציון אחד", "ציונים")}.` : ".");
export const zipLine = (z) => `${plural(z.count, "קובץ אחד", "קבצים")}, ${z.mb} MB`;
// what the person should know before the yes; `seen`: the works marked "עברתי" (a person looked at them, also when nothing was changed)
export function batchNotes(b, seen = new Set()) {
  const out = [], unseen = ((b && b.not_approved) || []).filter((id) => !seen.has(id)).length;
  if (unseen) out.push(`לידיעה: על ${plural(unseen, "עבודה אחת", "עבודות")} מהן עוד אף אחד לא עבר.`);
  if (b && b.too_big && b.too_big.length) out.push(`גדולות מדי ולא ייכללו: ${numList(b.too_big)}`);
  if (b && b.resubmitted && b.resubmitted.length) out.push(`הוגשו מחדש אחרי הבדיקה ולא ייכללו: ${numList(b.resubmitted)}`);
  return out;
}
// GET api/upload is the one upload of this computer: is it this assignment's
export const sendFor = (job, a) => !!(job && a && job.course === a.courseFolder && job.assignment === a.folder);
export const sendText = (job) => (job.phase === "verify" ? "קורא ממודל מה יש אצל כל סטודנט…" : job.phase === "grades" ? "מעלה את הציונים למודל…" : `מעלה קובץ ${Math.min((job.done || 0) + 1, job.total || 1)} מתוך ${job.total}…`);
export const sendPct = (job) => (job && job.total ? Math.round((100 * (job.done || 0)) / job.total) : 0);
// a stop that "המשך" may resume. "mismatch" (Moodle imported, the numbers are off) and "stale" are not: a person
// checks Moodle and prepares again, so nothing is imported twice by one click (tests/moodle/test_send_run.py)
export const RESUMABLE = ["needs_login", "user", "error"];
// "המשך" on a stopped upload (website/app.js startLocalSend(batch_id)): the same batch. A dry run goes on as a dry run,
// so "המשך" never turns it into a real upload: that takes the confirm panel's own "כן, להעלות". null: no "המשך"
// the upload script asks through this tab (website/app.js, the "message" listener; PR #199).
// Moodle's page may not connect to this computer (its Content-Security-Policy), so the script pasted there asks the
// tab that opened Moodle, by postMessage. Answered only for Moodle's page (moodleOrigin from /api/health) and only the
// four addresses of the script upload; the server still checks the run's token in the question.
export const MOODLE_ORIGIN = "https://moodle.bgu.ac.il";
export const RELAY_PATH = /^(next|zip|result|worksheet)\?[\w%.=&~+()-]*$/;
// a message: what to ask the system ({id, path, post, body}), or null when it is not answered at all
export function relayAsk(data, origin, moodleOrigin, hasSource) {
  const d = data;
  if (!d || typeof d.bodekAsk !== "number" || typeof d.path !== "string" || !hasSource) return null;
  if (origin !== (moodleOrigin || MOODLE_ORIGIN)) return null;
  if (!RELAY_PATH.test(d.path)) return null;
  const post = d.method === "POST";
  return { id: d.bodekAsk, path: d.path, post, body: post ? d.body : undefined };
}
// grades only (website/app.js prepareLocalSend / prepareLocalGrades): every marked work is already in Moodle and
// only grades wait. The confirm panel's line, as the current site words it
export const gradesOnlyText = (n) => `כל העבודות הבדוקות כבר במודל. ${n} ציונים יעלו עכשיו.`;
export const gradesOnly = (batch) => (!!batch && !((batch.zips || []).length) && Number(batch.grades) > 0 ? Number(batch.grades) : 0);

export const sendResume = (job) => (job && job.batch_id && RESUMABLE.includes(job.stopped)
  ? { batchId: job.batch_id, dryRun: !!job.dry_run, label: job.dry_run ? "המשך הבדיקה היבשה" : "המשך" } : null);
// the check against Moodle read only a part of the students (a filter left on in Moodle's table): the server's line says
// "הציגה רק N מתוך M". Not a pass: the person clears the filter and runs it again.
// Its source is the text of moodle_verify.summary (pinned by tests/new_ui/test_verify_advice.py). Follow-up once
// dashboard/actions.py may change: _verify_after puts moodle_rows / worksheet_rows into job.verify, and this reads them
export function verifyAdvice(job) {
  const m = job && job.phase === "verify" && /הציגה רק (\d+) מתוך (\d+)/.exec(job.message || "");
  return m ? `הטבלה במודל הציגה רק ${m[1]} מתוך ${m[2]} סטודנטים, ולכן זו לא בדיקה מלאה. מנקים את הסינון בטבלת ההגשות במודל ומריצים את הבדיקה שוב.` : "";
}
