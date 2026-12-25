// Numbers, dates and pieces of text, for the other files of this folder.

export const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d;

// A text with commands, file names and keys in it (the server's NO_KEY): its parts, each command or key marked ltr,
// so that inside a Hebrew line "ANTHROPIC_API_KEY=..." does not show as "...=ANTHROPIC_API_KEY", and neither do a
// folder's name in quotes ("1 - Submissions to grade" showed as "Submissions to grade - 1")
const LTR_RE = /(claude auth login|ANTHROPIC_API_KEY=\S*|\.env\b|start\.(?:bat|sh)\b|"(?=[^"]*[A-Za-z])[^"\u0590-\u05FF\n]+")/;
export const ltrParts = (text) => String(text ?? "").split(LTR_RE).map((t, i) => ({ t, ltr: i % 2 === 1 })).filter((p) => p.t);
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
