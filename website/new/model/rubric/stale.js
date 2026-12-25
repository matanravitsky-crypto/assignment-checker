// Works graded with an older rubric (GET api/new/rubric/stale): how many, whose, and what grading them again costs.

// s = {older, unknown, mine, free, others: {holder: count}, approved}: unapproved works graded with an older rubric (older), or with
// none recorded (unknown, shown apart). mine/free are what the button may send; others' works are only counted by holder
export const STALE_FALLBACK_USD = 0.6;     // a work's price before any grading run of this folder was measured
const workWord = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
// the numbers of my and free works among the older ones, and the unknown ones too when asked; sorted
export const staleIds = (s, includeUnknown) => {
  if (!s) return [];
  const ok = new Set([...(s.mine || []), ...(s.free || [])]);
  const pool = new Set([...(s.older || []), ...(includeUnknown ? (s.unknown || []) : [])]);
  return [...pool].filter((n) => ok.has(n)).sort();
};
export const staleHolders = (s) => Object.entries((s && s.others) || {}).sort((a, b) => a[0].localeCompare(b[0], "he"));
// the panel's headline: how many, and who holds the works that are not mine to regrade
export function staleLine(s) {
  const n = s && s.older ? s.older.length : 0;
  if (!n) return "";
  const head = n === 1 ? "עבודה אחת לא מאושרת נבדקה במחוון קודם" : `${n} עבודות לא מאושרות נבדקו במחוון קודם`;
  const held = staleHolders(s);
  return held.length ? `${head} (${held.map(([who, k]) => `${workWord(k, "עבודה אחת", "עבודות")} אצל ${who}`).join(", ")}: לא נבדקות כאן)` : head;
}
// what a regrade of `n` works costs: the average of this folder's grading runs, or $0.6 a work when none was measured
export const staleCost = (n, perWorkUsd) => Math.round(n * (perWorkUsd > 0 ? perWorkUsd : STALE_FALLBACK_USD) * 100) / 100;
// the yes: how many works and what it costs; nothing starts without it
export const staleAsk = (n, perWorkUsd) => `לבדוק שוב ${workWord(n, "עבודה אחת", "עבודות")} במחוון הנוכחי? ` +
  `העלות בערך $${staleCost(n, perWorkUsd)} (${perWorkUsd > 0 ? `$${perWorkUsd} לעבודה, לפי הבדיקות שרצו כאן` : `$${STALE_FALLBACK_USD} לעבודה: עוד לא נמדד כאן`}) ממנוי ה-Claude שלך. ` +
  "הציון וההערות של העבודות האלה יוחלפו, ועבודה מאושרת לא נבדקת שוב.";
// When to ask the server again (state = the S.stale of the page, now = {aid, sig, model, run}): never while a grading run is going
// (its buttons are off and every poll moves `sig`: one read when the run ends), otherwise when the assignment, its sig or the
// model of the quote changed. staleKeep: what stays on screen while the new answer comes: the last one of the same assignment
export const staleNeeds = (state, now) => !now.run && !(state && state.aid === now.aid && state.sig === now.sig && state.model === now.model);
export const staleKeep = (state, aid) => (state && state.aid === aid ? state.data || null : null);
export const STALE_UNKNOWN = "גם עבודות שלא נרשם איזה מחוון בדק אותן";
