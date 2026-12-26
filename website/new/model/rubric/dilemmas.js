// The dilemmas of a build (rubric/dilemmas.py).

// where a dilemma came up: the work's number when it is known, else how many times it was seen
export const dilemmaSeen = (d) => (d && d.work ? `עלתה בעבודה ${d.work}` : d && d.seen ? (d.seen === 1 ? "נראה בעבודה אחת" : `נראה ב-${d.seen} עבודות`) : "");
export function dilemmaCounts(items) {
  const list = Array.isArray(items) ? items : [];
  const decided = list.filter((d) => d && d.decision).length;
  return { open: list.length - decided, decided };
}
const SCOPE_LABELS = { section: "בסעיף", assignment: "בכל המטלה", course: "הצעה לכל הקורס" };
export const scopeLabel = (scope) => SCOPE_LABELS[scope] || "";
const SOURCE_LABELS = { chair: "הוועדה", "new-grader": "בודק חדש", lint: "בדיקת המחוון", import: "ייבוא", calibration: "כיול", sample: "עבודה לדוגמה", manual: "של בודק" };
export const sourceLabel = (source) => SOURCE_LABELS[source] || "";
// what a card's answer is: the option picked (an index) or my own words, and where it goes: "נוגע לכל הקורס" is a proposal for the
// course, else a dilemma about a section is decided in that section and any other for the whole assignment. null = nothing answered
export function dilemmaDecision(card, item) {
  card = card || {};
  const options = (item && item.options) || [];
  const text = card.pick === "other" ? String(card.other || "").trim() : card.pick != null && card.pick !== "" ? String(options[Number(card.pick)] || "").trim() : "";
  if (!text) return null;
  return { text, scope: card.course ? "course" : item && item.section ? "section" : "assignment" };
}
// the yes before an approval that changes the points of questions already graded (409 pointsChange of POST approve)
export function pointsAsk(pc) {
  pc = pc || {};
  const lines = Object.keys(pc.now || {}).filter((k) => (pc.new || {})[k] !== pc.now[k]).map((k) => `${k}: ${pc.now[k]} ← ${pc.new[k]}`);
  return `האישור משנה את הניקוד של שאלות ש-${pc.count} עבודות כבר נבדקו (או נבדקות) לפיהן:\n${lines.join("\n")}\nהעבודות האלה לא נבדקות מחדש לבד. להמשיך באישור?`;
}
