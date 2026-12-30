// Where the rubric of an assignment stands (GET api/new/rubric, dashboard/new_rubric.py): the phase, the list of steps, the lock.

// The phase the screen is in. A build or an approval running on THIS computer is "building" / "publishing"; another
// computer's fresh run lock with no job here is "elsewhere" (nothing is started over it); then the draft's step, where a
// draft that was building with no job and no lock is "interrupted" (a restart lost the job); a draft that cannot be read
// (draft.error) or a Draft folder with no State.json (draft.orphan) decides nothing and the files do; with no draft, the
// delivered files: approved, delivered, or start.
export function rubricPhase(r) {
  r = r || {};
  const job = r.job, d = r.draft && !r.draft.error && !r.draft.orphan ? r.draft : null, f = r.file || {};
  if (job && job.running && job.kind === "build") return "building";
  if (job && job.running && (job.kind === "approve" || job.kind === "publish")) return "publishing";
  if (job && job.running && job.kind === "import") return "importing";                 // an existing rubric being read: its own phase (never a build, an approve or an approved draft)
  if (!r.lock && r.draft && !r.draft.error && !r.draft.orphan && r.draft.step === "importing") return "importing";   // the same, after a restart or a failed run: the screen says so and offers a new try (a lock with no job here is another computer's run: "elsewhere" below)
  if (job && job.running && job.kind === "round") return "approve";    // a remark round runs inside the approve phase (its progress is shown there), also while it opens the draft
  if (job && job.running && job.kind === "questions") return "dilemmas";   // Claude looks for more questions: the ones already here stay on the screen
  if (job && job.running && job.kind === "samples") return "samples";  // sample works graded by the draft: their own phase shows the progress, whatever the step
  // a running "calibrate" job has no line of its own: it reads the grading notes with no draft open (the phase stays "approved", where its progress is shown), and the draft it opens when it has dilemmas has the step "dilemmas"
  if (r.lock && !(job && job.running)) return "elsewhere";
  if (d) return d.step === "building" ? "interrupted" : ["dilemmas", "samples", "approve"].includes(d.step) ? d.step : "approve";
  if (!f.md && !f.pdf) return "start";
  return f.approved ? "approved" : "delivered";
}

// the delivered rubric as one text when it is not the one the page has of the assignment (`have`, api/state), else ""
const fileText = (f) => (f ? JSON.stringify([f.pdf, f.pdfAt, f.md, f.approved, f.rounds]) : "");
export const deliveredFile = (have, now) => (now && fileText(now) !== fileText(have) ? fileText(now) : "");

const RUBRIC_STEPS = [["build", "חומרים ובנייה"], ["dilemmas", "שאלות (רשות)"], ["samples", "5 עבודות לדוגמה (רשות)"], ["approve", "אישור"]];
// which of the four steps is done, now or waits in each phase
const STEP_NOW = { start: 0, importing: 0, building: 0, interrupted: 0, elsewhere: 0, dilemmas: 1, samples: 2, approve: 3, publishing: 3, delivered: 3, approved: 4 };
// with the state of the screen (`r`): an optional step that was passed over says so ("passed") and has no check mark, and the
// steps of an open draft can be opened (`go`) while nothing runs
export function rubricSteps(phase, r) {
  const now = STEP_NOW[phase] ?? 0, drafted = !!(r && r.draft && ["dilemmas", "samples", "approve"].includes(phase));
  const idle = drafted && !r.lock && !(r.job && r.job.running), D = (r && r.dilemmas) || {}, open = Number(D.open) || 0;
  return RUBRIC_STEPS.map(([key, label], i) => {
    const st = { key, label, state: i < now ? "done" : i === now ? "now" : "wait" };
    if (drafted && i < now) {
      if (key === "dilemmas" && open) { st.state = "passed"; st.note = open === 1 ? "אחת פתוחה" : `${open} פתוחות`; }
      else if (key === "dilemmas" && !Number(D.decided)) { st.state = "passed"; st.note = "אין"; }
      if (key === "samples" && !(r.samples && Number(r.samples.count) > 0)) { st.state = "passed"; st.note = "לא נבדקו"; }
    }
    if (idle && i > 0 && i !== now) st.go = true;
    return st;
  });
}
// what the start screen lists (rubric.materials): each item, whether it is there and where a missing one is fixed. The points
// are "confirmed" when the details say so, or the key / a delivered rubric holds them (the server says true)
export function startItems(m) {
  m = m || {};
  const items = [
    { key: "sheet", label: "דף התרגיל", ok: !!(m.sheet && m.sheet.length), link: "#details" },
    { key: "solution", label: "הפתרון הרשמי", ok: !!m.solution, link: "#details" },
    { key: "points", label: "ניקוד לכל סעיף", ok: !!m.points, link: "#details" },
    { key: "confirmed", label: "אישור הניקוד", ok: !!m.pointsConfirmed, link: "#details" },
    { key: "submissions", label: "עבודות שנמשכו", ok: Number(m.submissions) > 0, link: "#pull" },
  ];
  const missing = items.filter((i) => !i.ok).map((i) => i.label);
  return { items, missing, ready: !missing.length };
}
// how long another computer's run lock has been held, in minutes (null when the time cannot be read)
export function lockAgeMinutes(lock, now) {
  const t = lock && lock.since ? new Date(lock.since).getTime() : NaN;
  return Number.isFinite(t) ? Math.max(0, Math.round((now - t) / 60000)) : null;
}
export function lockLine(lock, now) {
  const t = lock && lock.since ? new Date(lock.since) : null, age = lockAgeMinutes(lock, now);
  if (age == null) return `${lock && lock.who ? lock.who : "מחשב אחר"} בונה את המכוון עכשיו.`;
  const hh = String(t.getHours()).padStart(2, "0"), mm = String(t.getMinutes()).padStart(2, "0");
  const ago = age < 60 ? `${age} דקות` : `${Math.floor(age / 60)} שעות`;
  return `${lock.who} בונה את המכוון, מאז ${hh}:${mm} (לפני ${ago}).`;
}
