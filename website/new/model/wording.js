// The team's wording of the questions and the solutions (GET/POST api/reference).
import { normLabel } from "./questions.js";

// The three fields report/reference_edits.py keeps a team wording for (a test compares them with report.REFERENCE_FIELDS)
export const REF_FIELDS = ["question", "final", "solution"];
export const REF_TITLES = { question: "השאלה", final: "התשובה הסופית", solution: "הפתרון" };
// one row per question of the rubric, in its order, with what api/reference answered for it (matched without spaces,
// as a mark's part is: the server's label may have another spacing) or null when it answered nothing for it
export function refRows(a, questions) {
  const by = new Map();
  (Array.isArray(questions) ? questions : []).forEach((r) => { const k = normLabel(r && r.label); if (!by.has(k)) by.set(k, r); });
  return ((a && a.rubric) || []).map((q) => ({ label: q.label, ref: by.get(normLabel(q.label)) || null }));
}
// the server's wording is HTML-escaped text (the formulas stay between $...$): as plain text for a person and a textarea
const htmlPlain = (h) => String(h ?? "").replace(/<br\s*\/?>|<\/p>/gi, "\n").replace(/<[^>]*>/g, "")
  .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&").trim();
const plainList = (l, sep) => (Array.isArray(l) ? l : []).map(htmlPlain).filter(Boolean).join(sep);
// one field of one question: {lecturer: the lecturer's wording, team: {text, by, at} | null, text: what is shown and what
// the textarea opens with}. The lecturer's final answer is the sheet's boxed ones, or the rubric's answer when there is no sheet
export function refField(ref, field) {
  const r = ref || {}, team = (r.edits && r.edits[field]) || null;
  const lecturer = field === "question" ? htmlPlain(r.question)
    : field === "final" ? (plainList(r.final, "\n") || htmlPlain(r.answer))
    : (plainList(r.solutions, "\n\n") || htmlPlain(r.outline));
  return { lecturer, team, text: team ? team.text : lecturer };
}
