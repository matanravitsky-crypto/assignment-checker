// "Claude, מה הבנת?": the answer of POST api/new/course-settings/understand as rows, and putting one into the form.
import { CS_LEVELS, CS_MODES } from "./course-settings.js";
import { nonBlank } from "./grading.js";

// the settings Claude may name, as the server checks them (new_understand.KNOWN): the key, and the values save takes
const UND_KEYS = { level: CS_LEVELS, "ignore.calc": [true, false], "ignore.copy": [true, false], "moodle.mode": CS_MODES };
export const UND_KIND = { rule: "כלל לבדיקה", setting: "הגדרה", question: "לא ברור" };
const UND_UNCLEAR = "לא ברור מה הכוונה בשורה הזו.";
const undSetting = (x) => (!!x && typeof x === "object" && Object.prototype.hasOwnProperty.call(UND_KEYS, x.key)
  && UND_KEYS[x.key].includes(x.value) ? x : null);
// the server's answer as rows: {line, kind, label (the kind's word), note, setting (or null), text ("setting → value")}.
// What the page can't apply is unclear, never a setting (the server already checks it; this page does not trust a
// bad answer either); a line with no text is left out
export function understandRows(answer) {
  const items = answer && typeof answer === "object" && Array.isArray(answer.items) ? answer.items : [];
  return items.filter((x) => x && typeof x === "object" && nonBlank(x.line)).map((x) => {
    const setting = x.kind === "setting" ? undSetting(x.setting) : null;
    const kind = setting ? "setting" : x.kind === "rule" ? "rule" : "question";
    const note = typeof x.note === "string" && x.note.trim() ? x.note.trim() : kind === "question" ? UND_UNCLEAR : "";
    return { line: x.line.trim(), kind, label: UND_KIND[kind], note, setting,
      text: setting ? `${setting.label} → ${setting.valueLabel}` : "" };
  });
}
const undPath = (key) => key.split(".");
// the form with exactly that setting in it ("להחיל"): a copy, the draft given is not changed; anything the page does
// not know changes nothing. The person still presses "שמור"
export function applySetting(draft, setting) {
  const d = JSON.parse(JSON.stringify(draft));
  const s = undSetting(setting);
  if (!s) return d;
  const [a, b] = undPath(s.key);
  if (b) d[a] = { ...(d[a] || {}), [b]: s.value }; else d[a] = s.value;
  return d;
}
// the form already says it (the button is then not needed)
export const settingIn = (draft, setting) => {
  const s = undSetting(setting);
  if (!s || !draft) return false;
  const [a, b] = undPath(s.key);
  return (b ? (draft[a] || {})[b] : draft[a]) === s.value;
};
