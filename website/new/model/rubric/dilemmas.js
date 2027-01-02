// The questions about a rubric that wait for a person (rubric/dilemmas.py): blocks of ten, and what an answer is.

// where a question came up: the work's number when it is known, else how many times it was seen
export const dilemmaSeen = (d) => (d && d.work ? `עלתה בעבודה ${d.work}` : d && d.seen ? (d.seen === 1 ? "נראה בעבודה אחת" : `נראה ב-${d.seen} עבודות`) : "");
export function dilemmaCounts(items) {
  const list = Array.isArray(items) ? items : [];
  const decided = list.filter((d) => d && d.decision).length;
  return { open: list.length - decided, decided };
}
// The block of questions on the screen: the ids shown so far that are still there, filled up to `size` open ones when it is new or
// `more` was asked for. An answered question leaves its place empty: the next ones come only when the person asks for them
export function dilemmaBlock(items, shown, size, more) {
  const open = (items || []).filter((d) => d && !d.decision), had = new Set(shown || []);
  const now = open.filter((d) => had.has(d.id) || d.source === "manual"), rest = open.filter((d) => !had.has(d.id) && d.source !== "manual");
  const next = more || !now.length ? rest.slice(0, size) : [];
  return { block: open.filter((d) => now.includes(d) || next.includes(d)).map((d) => d.id), waiting: rest.length - next.length };
}
const SCOPE_LABELS = { section: "בסעיף", assignment: "בכל המטלה", course: "הצעה לכל הקורס" };
export const scopeLabel = (scope) => SCOPE_LABELS[scope] || "";
const SOURCE_LABELS = { chair: "", "new-grader": "", lint: "בדיקת המכוון", import: "ייבוא", calibration: "כיול", sample: "מעבודה שנבדקה", manual: "שלכם" };
export const sourceLabel = (source) => SOURCE_LABELS[source] || "";
// the first ready answer is what holds when nobody answers (rubric/dilemmas.py settle), in the questions Claude asks
export const hasDefault = (item) => !!item && ["chair", "new-grader"].includes(item.source) && !!(item.options || []).length;
// what a card's answer is: the option picked (an index) or my own words, and where it goes: "נוגע לכל הקורס" is a proposal for the
// course, else a question about a section is decided in that section and any other for the whole assignment. null = nothing answered
export function dilemmaDecision(card, item) {
  card = card || {};
  const options = (item && item.options) || [];
  const text = card.pick === "other" ? String(card.other || "").trim() : card.pick != null && card.pick !== "" ? String(options[Number(card.pick)] || "").trim() : "";
  if (!text) return null;
  return { text, scope: card.course ? "course" : item && item.section ? "section" : "assignment" };
}
// the answers in the cards that are not saved yet, in the order of the list: [{id, text, scope}]. An answered question that is open again
// counts only when its answer changed
export const dilemmaAnswers = (items, cards) => (items || []).flatMap((d) => {
  const got = dilemmaDecision((cards || {})[d.id], d), was = d.decision;
  return got && !(was && was.text === got.text && was.scope === got.scope) ? [{ id: d.id, ...got }] : [];
});
// the yes before an approval that changes the points of questions already graded (409 pointsChange of POST approve)
export function pointsAsk(pc) {
  pc = pc || {};
  const lines = Object.keys(pc.now || {}).filter((k) => (pc.new || {})[k] !== pc.now[k]).map((k) => `${k}: ${pc.now[k]} ← ${pc.new[k]}`);
  return `האישור משנה את הניקוד של שאלות ש-${pc.count} עבודות כבר נבדקו (או נבדקות) לפיהן:\n${lines.join("\n")}\nהעבודות האלה לא נבדקות מחדש לבד. להמשיך באישור?`;
}
