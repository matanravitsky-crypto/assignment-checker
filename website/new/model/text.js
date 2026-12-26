// Numbers, dates and pieces of text, for the other files of this folder.

export const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d;

// A text with commands, file names and keys in it (the server's NO_KEY): its parts, each command or key marked ltr,
// so that inside a Hebrew line "ANTHROPIC_API_KEY=..." does not show as "...=ANTHROPIC_API_KEY", and neither do a
// folder's name in quotes ("1 - Submissions to grade" showed as "Submissions to grade - 1")
const LTR_RE = /(claude auth login|ANTHROPIC_API_KEY=\S*|\.env\b|start\.(?:bat|sh)\b|"(?=[^"]*[A-Za-z])[^"\u0590-\u05FF\n]+")/;
export const ltrParts = (text) => String(text ?? "").split(LTR_RE).map((t, i) => ({ t, ltr: i % 2 === 1 })).filter((p) => p.t);

// A note of the grader is plain text, math and all: "הנקודה (1,-1) שייכת". Inside a Hebrew line the browser turns such a piece
// around ((1,-1) showed as (1-,1)), so its parts come with each formula marked ltr. A formula: a stretch with no Hebrew that
// has an operator or a bracket in it, without the hyphen of "ש-" before it and the punctuation around it.
const OPERATOR = /[=+\-−*/^_<>()[\]{}|,≤≥≠≈∈∉⊂⊆⊃⊇∩∪∅·×÷→⇒⇔⟺⟸⟹√∞]/, VALUE = /[A-Za-z0-9\u0370-\u03FF\u2070-\u209F∅⇒⇔⟺⟸⟹]/;
const depth = (t) => [...t].reduce((n, c) => n + ("([{".includes(c) ? 1 : ")]}".includes(c) ? -1 : 0), 0);
function formula(t, before) {
  let a = 0, b = t.length;
  if (/[\u0590-\u05FF]$/.test(before) && /^[-–]/.test(t)) a = 1;
  a += t.slice(a).match(/^(?:\s|[-–•]\s|[.,;:!?"'])*/)[0].length;
  while (b > a && /[\s.,;:!?"'–-]/.test(t[b - 1])) b -= 1;
  while (b > a && depth(t.slice(a, b)) < 0 && /[)\]}]/.test(t[b - 1])) b -= 1;
  while (b > a && depth(t.slice(a, b)) > 0 && /[([{]/.test(t[a])) a += 1;
  const x = t.slice(a, b);
  return x.length > 1 && OPERATOR.test(x) && VALUE.test(x) ? [a, b] : null;
}
export function mathParts(text) {
  const out = [], put = (t, ltr) => { const last = out[out.length - 1]; if (t && last && !last.ltr && !ltr) last.t += t; else if (t) out.push({ t, ltr }); };
  let before = "";
  for (const run of String(text ?? "").split(/([\u0590-\u05FF]+)/)) {
    let piece = "", open = 0;
    const pieces = [];                                       // cut at ", " and ". " that are not inside brackets: each side is its own
    for (let i = 0; i < run.length; i += 1) {
      piece += run[i]; open += "([{".includes(run[i]) ? 1 : ")]}".includes(run[i]) ? -1 : 0;
      if (run[i] === "\n" || (open <= 0 && /[.,;:!?]/.test(run[i]) && /\s/.test(run[i + 1] || ""))) { pieces.push(piece); piece = ""; }
    }
    for (const p of [...pieces, piece]) {
      const at = formula(p, before);
      if (at) { put(p.slice(0, at[0]), false); put(p.slice(at[0], at[1]), true); put(p.slice(at[1]), false); } else put(p, false);
      before += p;
    }
    before = before.slice(-1);
  }
  return out;
}
// the same for a place that takes text only (a title): the marks that isolate a formula, U+2066 and U+2069
export const mathIsolated = (text) => mathParts(text).map((p) => (p.ltr ? `\u2066${p.t}\u2069` : p.t)).join("");
export const chars = (s) => [...String(s)].length;  // as Python's len: an emoji is one

// a time as course_settings writes "at": local, to the second, with its offset ("2026-12-21T09:05:07+02:00")
const pad2 = (n) => String(n).padStart(2, "0");
export function localIso(d) {
  const off = -d.getTimezoneOffset(), a = Math.abs(off);
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`
    + `${off >= 0 ? "+" : "-"}${pad2(Math.floor(a / 60))}:${pad2(a % 60)}`;
}
export const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
export const thousands = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
export const num = (x) => (Number.isFinite(Number(x)) ? Number(x) : 0);
