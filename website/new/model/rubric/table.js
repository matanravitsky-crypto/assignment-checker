// The table of the rubric (rubric/edit.py): the points and the errors, their totals, and what does not add up.
import { num } from "../text.js";

export const ERROR_TYPES = ["הבנה", "חוסר", "חישוב", "סימון", "נימוק חסר"];       // validate_rubric.TYPES
// the strict deduction of a plain whole number: the regular one + 1, at most the section's points (the validator's rule);
// null for anything else (a range, "עד 3"): the file's own strict stays
export function strictOf(regular, sectionPoints) {
  if (!/^\s*\d+\s*$/.test(String(regular))) return null;
  return Math.min(Number(regular) + 1, Number(sectionPoints));
}
// an error row with a new regular deduction, and its strict (the stored one when the regular is not a whole number)
export function setRegular(err, value, sectionPoints) {
  const v = String(value).trim(), s = strictOf(v, sectionPoints);
  return { ...err, regular: v, strict: s == null ? err.strict : String(s) };
}
// a copy of the table whose points follow its steps: a section = the sum of its steps, a question = the sum of its sections × count
export function withPoints(r) {
  const out = JSON.parse(JSON.stringify(r || {}));
  for (const q of out.questions || []) {
    let total = 0;
    for (const sec of q.sections || []) {
      sec.points = (sec.steps || []).reduce((p, st) => p + num(st.points), 0);
      total += sec.points * (Math.floor(num(sec.count)) || 1);
    }
    if ((q.sections || []).length) q.points = total;
  }
  return out;
}
// per question of the table: its total (sections × count) against what grading uses now (`points`, by assignment label, as
// GET api/new/rubric/table gives it). Which labels a question sets is what the server says (`matches`, per question
// [{label, letter}], from deliver.label_matches, the one mapping): the JS never cuts a label to find its question or section
// ("8א" of "וקטורים 8" and "8" of "וקטורים 8" are the server's to say, Ruling L1b). Without `matches` (an older server),
// the label that ends with `n`. A difference (ok false) is shown as a warning, never a block: the new total takes effect at
// approve, after a yes
export function tableTotals(r, points, matches) {
  const keys = Object.keys(points || {});
  return ((r && r.questions) || []).map((q, i) => {
    const n = String(q.n == null ? "" : q.n).trim();
    const total = (q.sections || []).length
      ? q.sections.reduce((p, sec) => p + num(sec.points) * (Math.floor(num(sec.count)) || 1), 0) : num(q.points);
    // section-level labels ("9א"): the server says which labels a question sets (matches, the one mapping, deliver.question_labels);
    // each is compared on its own, with the points of its section (× count, shared by the letters of a section)
    const mine = ((matches && matches[i]) || []).filter((m) => m.letter);
    if (mine.length) {
      const parts = mine.map((m) => {
        const t = (q.sections || []).reduce((p, sec) => {
          const letters = String(sec.letter == null ? "" : sec.letter).split(",").map((x) => x.trim()).filter(Boolean);
          return letters.includes(m.letter) ? p + num(sec.points) * (Math.floor(num(sec.count)) || 1) / (letters.length > 1 ? letters.length : 1) : p;
        }, 0);
        const e = num((points || {})[m.label]) || null;
        return { label: m.label, total: t, expected: e, ok: e == null || e === t };
      });
      const known = parts.every((x) => x.expected != null);
      return { label: n, total, expected: known ? parts.reduce((p, x) => p + x.expected, 0) : null, ok: parts.every((x) => x.ok), parts };
    }
    // question level: the label the server says (letter ""); without one, the label that ends with `n`
    const said = ((matches && matches[i]) || []).find((m) => !m.letter);
    const label = said ? said.label : n ? keys.find((k) => k === n || k.endsWith(" " + n)) : undefined;
    const expected = label !== undefined && num((points || {})[label]) ? num(points[label]) : null;
    return { label: label !== undefined ? label : n, total, expected, ok: expected == null || expected === total };
  });
}
// the one warnings banner of the table screen: what the server says the table and the assignment's labels disagree on
// (`coverage` of GET api/new/rubric/table, Ruling L1c: a section with no label, a label with no section; no edit on the
// screen changes them) and what the last save said (`msg.warnings`), each line once
export function tableWarnings(data, msg) {
  const out = [];
  for (const w of [...((data && data.coverage) || []), ...((msg && msg.warnings) || [])]) if (!out.includes(w)) out.push(w);
  return out;
}
