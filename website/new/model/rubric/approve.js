// Before the approval: what blocks it, what only warns, and dropping a draft.

// Ruling F2-render-hash: State.json and rubric.json came from another computer, its Rubric.md / Rubric.pdf not yet (draft.syncing)
export const SYNCING_LINE = "הטיוטה עוד מסתנכרנת ממחשב אחר: יש לחכות שהסנכרון יסתיים ולנסות שוב";
// the yes before a discard (Ruling F3-discard-remarks): the remarks its rounds handled come back open; how many, from the state the
// screen has (the ids in r.rounds that are not open now; the server counts the same from the files)
export function discardAsk(r) {
  const open = new Set((((r && r.remarks) || {}).open || []).map((x) => x && x.id));
  const back = new Set();
  for (const round of (r && r.rounds) || []) for (const id of (round && round.remarks) || []) if (!open.has(id)) back.add(id);
  const n = back.size;
  const more = n === 1 ? "\nהערה אחת שטופלה בסבבי הטיוטה תחזור להיות פתוחה." : n > 1 ? `\n${n} הערות שטופלו בסבבי הטיוטה יחזרו להיות פתוחות.` : "";
  return `לזרוק את הטיוטה?\nהשינויים שנערכו בה יאבדו, והמכוון שנמסר נשאר כמו שהוא.${more}`;
}
// what stands between the draft and its approval: not rendered from the table as it is blocks (or still syncing from another
// computer); open dilemmas and no sample works only warn (r.dilemmas / r.samples come with their tasks: absent = nothing known, and
// the samples line shows)
export function approveGates(r) {
  r = r || {};
  const gates = [];
  if (r.draft && r.draft.syncing === true) gates.push({ text: SYNCING_LINE, blocking: true });     // Ruling F2: the files are not here yet
  else if (!r.draft || r.draft.rendered !== true) gates.push({ text: "ה-PDF וה-Rubric.md לא נבנו מהטבלה כמו שהיא עכשיו: בונים אותם שוב לפני האישור", blocking: true });
  const imported = !!(r.table && r.table.kind === "imported");
  if (r.table && r.table.problems && r.table.problems.length) {
    if (imported) for (const p of r.table.problems) gates.push({ text: p, blocking: true });           // an import: each line names its label
    else gates.push({ text: "בטבלה יש שגיאות שצריך לתקן לפני האישור", blocking: true });
  }
  if (imported && /\[\?\]/.test(r.table.markdown || "")) gates.push({ text: "במכוון נשארו סימוני [?] (מילים לא ברורות): אפשר לאשר, והבדיקה תקרא אותם כמו שהם", blocking: false });
  const open = r.dilemmas && Number(r.dilemmas.open) || 0;
  if (open > 0) gates.push({ text: open === 1 ? "שאלה אחת עוד פתוחה: אפשר לאשר גם ככה" : `${open} שאלות עוד פתוחות: אפשר לאשר גם ככה`, blocking: false });
  const remarks = ((r.remarks || {}).open || []).length;
  if (remarks) gates.push({ text: `${remarks === 1 ? "הערה אחת" : `${remarks} הערות`} על המכוון עוד לא נכנסו אליו: אפשר לאשר גם ככה, והן יישארו פתוחות`, blocking: false });
  if (!(r.samples && Number(r.samples.count) > 0)) gates.push({ text: "הוועדה עוד לא עברה על עבודות לפי הטיוטה: אפשר לאשר גם בלי", blocking: false });
  return gates;
}
