// The notes a person is changing on one work, before they are saved: several may wait together, and none is lost quietly.
// An edit: {key: "m<i>", i, text, deduct, was: {text, deduct, page, part}, box?, at?} of a mark (box: its box was moved
// here; at: its note was, [] = back to where the system puts it; both in thousandths of the student's page), or a note of my
// own {key: "new<k>", add: {page, x0..y1}, text, qi, deduct}. Both may carry rm {on, text}, a remark on the rubric.
import { noteText } from "./review.js";

export function newEdit(sub, i) {
  const m = ((sub && sub.marks) || [])[i];
  if (!m) return null;
  const text = String(m.text ?? ""), deduct = Number(m.deduct) || 0;
  return { key: `m${i}`, i, text, deduct, was: { text, deduct, page: Number(m.page) || 0, part: String(m.part ?? "") } };
}
const wordsChanged = (e) => (e.add ? !!noteText(e.text) : noteText(e.text) !== noteText((e.was || {}).text));
const remarkTyped = (e) => !!(e.rm && e.rm.on && noteText(e.rm.text));
export const editMoved = (e) => !!e && !e.add && (!!e.box || e.at !== undefined);
// something in it would be lost if it closed. A note of my own with no text yet holds nothing
export const editChanged = (e) => !!e && (wordsChanged(e) || remarkTyped(e) || editMoved(e) || (!e.add && Number(e.deduct) !== Number((e.was || {}).deduct)));

// what waits to be saved: the notes put aside, and the open one when it changed, in the order they were begun
export function pendingEdits(kept, open) {
  const all = Object.values(kept || {}).filter((e) => !open || e.key !== open.key);
  return (open ? all.concat([open]) : all).filter(editChanged);
}
// the open note put aside: kept when it changed, dropped when there is nothing to lose
export function parkEdit(kept, open) {
  const out = { ...(kept || {}) };
  if (!open) return out;
  if (editChanged(open)) out[open.key] = open; else delete out[open.key];
  return out;
}
// a key for one more note of my own
export function newKey(kept, open) {
  const taken = new Set([...Object.keys(kept || {}), open ? open.key : ""]);
  let k = 1;
  while (taken.has(`new${k}`)) k++;
  return `new${k}`;
}

const placeOf = (e) => ({ ...(e.box ? { box: e.box } : {}), ...(e.at !== undefined ? { at: e.at } : {}) });
// the edits as one draft for reviewBody: {edits: {i: …}, adds: […], feedback}
export function draftFrom(a, list, feedback) {
  const rubric = (a && a.rubric) || [], edits = {}, adds = [];
  for (const e of list || []) {
    if (e.add) adds.push({ ...e.add, text: e.text, part: rubric[e.qi] ? rubric[e.qi].label : "", deduct: e.deduct });
    else edits[e.i] = e.remove ? { remove: true } : { text: e.text, deduct: e.deduct, ...placeOf(e) };
  }
  return { edits, adds, feedback };
}
// the first note that cannot be saved as it is: {key, why: "empty" | "empty-add" | "question"}, or null
export function badEdit(a, list) {
  const rubric = (a && a.rubric) || [];
  for (const e of list || []) {
    if (e.remove) continue;
    if (!noteText(e.text)) return { key: e.key, why: e.add ? "empty-add" : "empty" };
    if (e.add && !rubric[e.qi]) return { key: e.key, why: "question" };
  }
  return null;
}

// The work changed in the system while notes were being changed: each edit moves to the same note of the work as it is
// now (the one mark with its page, part and old text), and a note of my own stays. {kept: {key: edit}, lost: [edits]}
export function rebaseEdits(sub, list) {
  const marks = (sub && sub.marks) || [], kept = {}, lost = [];
  for (const e of list || []) {
    if (e.add) { kept[e.key] = e; continue; }
    const was = e.was || {};
    const same = marks.map((m, i) => ({ m, i })).filter(({ m }) => Number(m.page) === was.page && String(m.part ?? "") === was.part
      && noteText(m.text) === noteText(was.text));
    if (same.length !== 1) { lost.push(e); continue; }
    const next = { ...newEdit(sub, same[0].i), text: e.text, deduct: e.deduct, ...placeOf(e), ...(e.rm ? { rm: e.rm } : {}) };
    if (editChanged(next)) kept[next.key] = next;
  }
  return { kept, lost };
}
// the words of edits that are gone, to show them once more: nothing typed disappears without a trace
export function lostWords(list) {
  const said = (list || []).flatMap((e) => [wordsChanged(e) ? noteText(e.text) : "", remarkTyped(e) ? noteText(e.rm.text) : ""]).filter(Boolean);
  return !said.length ? "" : ` ${said.length === 1 ? "הטקסט שכתבת ולא נשמר" : "מה שכתבת ולא נשמר"}: ${said.map((t) => `"${t}"`).join(" · ")}`;
}
