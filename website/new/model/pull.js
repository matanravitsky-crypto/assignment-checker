// The pull page: the Moodle link, the body of POST api/pull, and the progress of a pull.

// "https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=3438636&action=grading" or "3438636" → "3438636"
export const parseMoodleId = (text) => ((text || "").match(/[?&]id=(\d+)/) || (text || "").trim().match(/^(\d+)$/) || [])[1] || null;
// the assignment that already has this Moodle number, in any semester (the server refuses it too, but only after Moodle was opened)
export const moodleIdTaken = (assignments, a, id) => (assignments || []).find((o) => o && o.id !== (a || {}).id && String(o.moodleId || "") === String(id || "?")) || null;
// POST api/pull: {script} asks for the script and the page, {byScript} waits for the parts in Downloads and takes them
export const pullBody = (a, { moodleId, full, limit, script, byScript } = {}) => ({
  course: a.courseFolder, assignment: a.folder, ...(script && { script: true }), ...(moodleId && { moodleId }),
  ...(full && { full: true }), ...(!full && limit > 0 && { limit }), ...(byScript && { byScript: true }),
});
// between two direction marks (LRI…PDI), so "600 MB" and "40%" don't flip inside a Hebrew sentence
const iso = (t) => `\u2066${t}\u2069`;
const size = (b) => iso(b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : `${Math.round(b / 1e6)} MB`);
const LONG_WAIT = "לא סוגרים את כרום ולא מכבים את המחשב. ZIP גדול ממודל יכול לקחת כמה דקות.";
const HERE = "מכאן הכול קורה במחשב הזה, בלי מודל. אפשר לעבור לחלון אחר.";
// what the server says the pull is doing (GET api/pull, dashboard/actions.py PullProgress) → a step of four, the words,
// and percent: the download 0-60, checking the ZIP 60-70, extracting 70-90, numbering 90-100
export function pullPhase(p) {
  p = p || {};
  const f = p.total ? Math.min(p.done / p.total, 1) : 0, pct = iso(`${Math.round(100 * f)}%`);
  switch (p.phase) {
    case "paste": return { step: 0, pct: null, short: "מחכה להדבקה במודל…", text: "מחכה שתדביקו את הסקריפט בעמוד ההגשות במודל", hint: "ההורדה מתחילה ברגע שמדביקים, והחלקים נספרים כאן לבד. אחרי 10 דקות בלי הדבקה ההמתנה נגמרת." };
    case "connect": return { step: 0, pct: null, short: "בודק חיבור למודל…", text: "בודק שהתוסף של Claude בכרום מחובר ושכרום מחובר למודל (בדרך כלל עד דקה)…", hint: LONG_WAIT };
    case "claude": return { step: 0, pct: null, short: "Claude פותח את מודל…", text: "Claude פותח את מודל בכרום ומכין את ההורדה (בדרך כלל עד דקה)…", hint: LONG_WAIT };
    case "download": return {
      step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
      text: p.total ? `מוריד ממודל: ${size(p.done)} מתוך כ-${size(p.total)}` : `מוריד ממודל: ${size(p.done)} עד עכשיו`,
      hint: p.total ? LONG_WAIT : `${LONG_WAIT} זו ההורדה הראשונה של המטלה, אז עוד לא ידוע כמה גדול ה-ZIP.`,
    };
    case "parts": return {
      step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
      text: p.total ? `מוריד ממודל בחלקים: ${p.done} מתוך ${p.total} חלקים הגיעו` : `מוריד ממודל בחלקים: ${p.done} חלקים הגיעו עד עכשיו`,
      hint: LONG_WAIT,
    };
    case "check": return { step: 1, pct: Math.round(60 + 10 * f), short: "בודק את ה-ZIP…", text: `בודק שה-ZIP שלם: ${pct}`, hint: HERE };
    case "extract": return { step: 2, pct: Math.round(70 + 20 * f), short: "מחלץ…", text: `מחלץ את ה-ZIP: ${pct}`, hint: HERE };
    case "worksheet": return { step: 3, pct: 99, short: "מוריד את גיליון הציונים…", text: "מוריד ממודל את גיליון הציונים (בדרך כלל עד דקה)…", hint: LONG_WAIT };
    case "number": return { step: 3, pct: Math.round(90 + 10 * f), short: "ממספר הגשות…", text: `ממספר הגשות: ${p.done} מתוך ${p.total}`, hint: HERE };
    default: return { step: 0, pct: 1, short: "מתחיל…", text: "מתחיל משיכה ממודל…", hint: LONG_WAIT };
  }
}
// with the time left (eta_s: the server's guess from the phase's pace so far); after the download, about a minute here
export const etaText = (sec) => (sec == null ? "" : sec < 50 ? "נשארה פחות מדקה" : `נשארו בערך ${Math.round(sec / 60)} דקות`);
export function pullProgress(p) {
  const v = pullPhase(p), eta = etaText(p && p.eta_s);
  if (!eta) return v;
  return { ...v, text: `${v.text} · ${eta}${v.step === 0 ? " להורדה, ואחריה עוד כדקה במחשב" : ""}` };
}
// the pulls in the assignment's log (dashboard/actions.py _activity: one line per row of Pull log.csv), newest first; with
// who pulled and how many were new (`n`), where the server says it (a.pulls)
export function pullsOf(a, me) {
  const rows = [...((a && a.pulls) || [])];
  return ((a && a.log) || []).filter((l) => l.kind === "pull").map((l) => {
    const i = rows.findIndex((p) => String(p.at).slice(0, 16) === String(l.at).slice(0, 16));
    if (i < 0) return l;
    const [p] = rows.splice(i, 1);
    return { ...l, actor: (p.mine && me) || p.who, n: Number(p.new) || 0 };
  }).sort((x, y) => String(y.at || "").localeCompare(String(x.at || "")));
}
// who pulled how many works (a.pulls: a row per pull, dashboard/actions.py): each person once, the works that were new in
// their pulls, most first. A pull that brought nothing new adds nobody. `me`: the name to show for this computer's pulls
export function pulledBy(a, me) {
  const by = new Map();
  for (const p of (a && a.pulls) || []) {
    const who = (p.mine && me) || p.who, n = Number(p.new) || 0;
    if (!who || !n) continue;
    const was = by.get(who) || { who, n: 0, mine: false };
    by.set(who, { who, n: was.n + n, mine: was.mine || !!p.mine });
  }
  return [...by.values()].sort((x, y) => y.n - x.n);
}
// the manual pull's command (CLAUDE.md): an empty slot's first ingest also names its folders
export const pullManualCmd = (a) => `python -m moodle ingest ${a.moodleId || "<מזהה>"}${a.empty ? ` --course "${a.courseFolder}" --name "${a.folder}"` : ""}`;
