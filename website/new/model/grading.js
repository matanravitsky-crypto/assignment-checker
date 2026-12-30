// The grading page: what waits for whom, how many to grade, the body of "בדוק", and the progress of a run.
import { needsPerson, subsOf } from "./assignments.js";
import { etaText } from "./pull.js";

// dashboard/usage.summary as the state carries it ({costUsd, runs, ...}) or null: one line, said once on the home and grade pages.
// The figure is an API equivalent: grading runs on the person's own subscription and is not billed
export function usageLine(u) {
  if (!u) return "";
  const parts = [];
  if (u.runs) parts.push(`עלות הבדיקה עד עכשיו, בכל המטלות: $${u.costUsd} · ${u.runs} ריצות`);
  if (u.rubric && u.rubric.runs) parts.push(`${parts.length ? "בניית מכוונים" : "עלות בניית המכוונים עד עכשיו"}: $${u.rubric.costUsd}`);
  return parts.length ? `${parts.join(" · ")} · שווה ערך ל-API, לא חיוב` : "";
}

// The course settings in one line, as the grading reads them (grading/course_rules.text): a value it doesn't know
// counts as its default (an unknown level is normal, an `ignore` not exactly true is off, a rule needs a non-blank text)
const LEVEL_NAME = { lenient: "מקלה", normal: "רגילה", strict: "מחמירה" };
const IGNORE_NAME = [["calc", "טעויות חישוב"], ["copy", "טעויות בהעתקת השאלה"]];
export const nonBlank = (t) => typeof t === "string" && t.trim() !== "";
export function settingsLine(s) {
  s = s && typeof s === "object" ? s : {};
  const ig = s.ignore && typeof s.ignore === "object" ? s.ignore : {};
  const ignored = IGNORE_NAME.filter(([k]) => ig[k] === true).map(([, t]) => t);
  const rules = Array.isArray(s.learned) ? s.learned.filter((x) => x && typeof x === "object" && nonBlank(x.text)).length : 0;
  return [
    `רמה ${LEVEL_NAME[typeof s.level === "string" && Object.prototype.hasOwnProperty.call(LEVEL_NAME, s.level) ? s.level : "normal"]}`,
    ignored.length ? `מתעלמים מ${ignored.join(" ומ")}` : "",
    rules ? (rules === 1 ? "כלל אחד" : `${rules} כללים`) : "",
    s.free && typeof s.free === "object" && nonBlank(s.free.text) ? "הגדרות במילים שלך" : "",
  ].filter(Boolean).join(" · ");
}

// who took how many works to grade (website/app.js peopleHTML), most first
export function takenBy(a, me) {
  const g = gradeInfo(a, me);
  return [...(g.mine.all ? [{ who: g.mine.who, n: g.mine.all, mine: true }] : []), ...g.others.map((p) => ({ who: p.who, n: p.all, mine: false }))].sort((x, y) => y.n - x.n);
}
// The team's split of the grading (website/app.js info()): what waits for grading, what of it is mine, what is free,
// who holds the rest. `grading`: works this computer grades right now
export function gradeInfo(a, me) {
  const subs = subsOf(a), toGrade = subs.filter((s) => s.status === "pulled");
  const people = new Map();
  subs.forEach((s) => {
    if (!s.claim) return;
    const p = people.get(s.claim.who) || { who: s.claim.who, all: 0, left: 0 };
    p.all++;
    if (s.status === "pulled") p.left++;
    people.set(s.claim.who, p);
  });
  const myLeft = toGrade.filter((s) => !!me && !!s.claim && s.claim.who === me).map((s) => s.id);
  const free = toGrade.filter((s) => !s.claim).length;
  return {
    toGrade: toGrade.length, myLeft, free, canTake: myLeft.length + free,
    heldByOthers: toGrade.length - myLeft.length - free,
    grading: subs.filter((s) => s.status === "grading").length,
    mine: people.get(me) || { who: me, all: 0, left: 0 },
    others: [...people.values()].filter((p) => p.who !== me).sort((x, y) => y.all - x.all),
  };
}
// "בדוק" without Claude (website/app.js stageButton: "צריך מפתח Claude"): only when the check on this computer finished
// and said no. While it still checks (or health was not asked yet) the server decides, and says what is missing.
// The state is read once and says "no" while the system that just started still checks; health is asked again until it
// knows, so a "yes" of either one counts
export const claudeVia = (state, health) => (health && health.claudeVia) || (state && state.claudeVia) || null;
export const gradeOff = (state, health) => !!state && state.claude === false && !!health && health.checking === false && !health.claude;
// what the server answers then (grading/grade.py NO_KEY), shown on the page as it is, with its lines
export const GRADE_NO_KEY = "אין חיבור ל-Claude, ולכן אי אפשר לבדוק. אחת משתי הדרכים:\n"
  + "1. Claude Code מחובר במחשב (כמו להעלאה למודל): מריצים פעם אחת claude auth login.\n"
  + "2. מפתח API: מוסיפים לקובץ .env שבתיקיית הריפו שורה כזו:\n"
  + "    ANTHROPIC_API_KEY=...\n"
  + "ומפעילים מחדש את start.bat (ב-Mac: start.sh).";
// the works "בדוק N" sends: my works not graded yet, then free ones picked at random (as the server's claims "next"
// picks them, dashboard/actions.change_claims). Nothing is claimed here: the run claims what it grades
// (grading/grade.py: a work someone else took in the meantime stays theirs), so a run the server refuses claims nothing
export function gradeIds(a, me, n, rand = Math.random) {
  const I = gradeInfo(a, me), want = gradeCount(n, I.canTake);
  const free = subsOf(a).filter((s) => s.status === "pulled" && !s.claim).map((s) => s.id);
  const picked = [];
  while (free.length && I.myLeft.length + picked.length < want) picked.push(free.splice(Math.floor(rand() * free.length), 1)[0]);
  return [...I.myLeft, ...picked.sort()].slice(0, want);
}
// how many to grade now: what was asked, from 1 to what I can take; and the chips (website/app.js gradePickHTML)
export const gradeCount = (want, canTake) => Math.max(1, Math.min(Number(want) || 1, canTake));
export const gradeChips = (max) => [...new Set([25, 50, 100, max].filter((c) => c >= 1 && c <= max))];

// The body of POST api/grade, the one the current site sends (website/app.js runLocalGrade): the model, the parallel
// runs, the official solution and the grading instructions as saved on this computer by the current site
// (localStorage "ac:claude", "ac:instr.grade": the same origin), with its defaults when nothing was saved
export const GRADE_INSTR = [
  "לבדוק כל שאלה בנפרד, לפי המכוון ולפי הפתרון הרשמי.",
  "פתרון נכון בדרך אחרת מקבל ניקוד מלא.",
  "טענה בלי הוכחה או נימוק לא מקבלת ניקוד.",
  "לסמן על גבי העבודה את המקום המדויק של כל טעות, ולכתוב לידו הערה קצרה.",
  "אם כתב היד לא קריא או שהביטחון בציון נמוך, לסמן את העבודה לבדיקה ידנית.",
  "משוב בעברית, ענייני ומעודד. לפתוח במה שנעשה טוב.",
].join("\n");
export const GRADE_CLAUDE = { model: "claude-opus-5-5", parallel: 5, sendSolution: true };
export function gradeBody(a, ids, saved) {
  const c = (saved && saved.claude) || GRADE_CLAUDE, instr = saved && saved.instr != null ? saved.instr : GRADE_INSTR;
  return { course: a.courseFolder, assignment: a.folder, ids,
    model: c.model, parallel: c.parallel, sendSolution: c.sendSolution, instructions: instr,
    wholeAnswer: true };   // an answer that came back half written is asked for once more; the current site does not ask for it
}

// "לבדוק שוב עם Claude" (POST api/new/regrade): a graded or failed work that is not approved and not being graded now. A work
// another grader holds only when it waits for a person (the server's queue: needs review or failed), as the server decides
// (dashboard/new_api.py _regrade: the others stay theirs, and the new grade is written in my file)
export function regradable(sub, me) {
  if (!sub || sub.approved || sub.status === "grading" || !(sub.score != null || !!sub.failed)) return false;
  return !sub.claim || sub.claim.who === me || needsPerson(sub);
}
export const regradeBody = gradeBody;

// a grading run as GET api/grade gives it, and the line at its end (website/app.js followGrade)
export function gradeProgress(job) {
  const done = Object.keys((job && job.done) || {}).length, total = Number(job && job.total) || 0;
  return { done, total, pct: total ? Math.round((100 * Math.min(done, total)) / total) : 0,
    text: job && job.stopping ? `עוצר… (נבדקו ${done})` : `נבדקו ${done} מתוך ${total}…` };
}
// the time left by the pace so far; the first works end together (several run at once), so not before 5 of them did
export function gradeLeft(job, now) {
  const { done, total } = gradeProgress(job), ms = now - new Date((job && job.started_at) || NaN).getTime();
  if (!job || job.stopping || done < 5 || done >= total || !(ms > 0)) return "";
  return etaText((ms / 1000 / done) * (total - done));
}
export function gradeEnd(job) {
  const r = (job && job.report) || {};
  const failed = Object.keys(r.failed || {}).length, stopped = (r.stopped || []).length;
  return { text: job.error || `${stopped ? "הבדיקה נעצרה" : "הבדיקה הסתיימה"}: ${job.summary}`, warn: !!(job.error || failed || stopped) };
}
