// Which works "בדוק" takes: a number of them (grading.js: gradeIds), or the ones a person pointed at on the map of all the works.
import { subsOf } from "./assignments.js";

// what a work is on the map. Only "mine", "free" and "failed" (graded once, no result) can be pointed at; another grader's stays theirs
export function tileKind(sub, me) {
  if (sub.status === "grading") return "grading";
  if (sub.status !== "pulled") return "graded";
  if (sub.claim && sub.claim.who !== me) return "held";
  return sub.failed ? "failed" : sub.claim ? "mine" : "free";
}
const CAN = ["mine", "free", "failed"];
export const TILE_TEXT = { graded: "נבדקה", grading: "נבדקת עכשיו", held: "אצל בודק אחר", mine: "שלך, מחכה לבדיקה", free: "מחכה לבדיקה", failed: "הבדיקה הקודמת נכשלה" };
export const PICK_SHOWS = [["left", "מחכות"], ["done", "נבדקו"], ["all", "הכול"]];

// the map: {tiles: [{id, kind, can, who}], counts: {left, done, all}}. A search looks in all the works, whatever the filter shows
export function pickTiles(a, me, show, find) {
  const all = subsOf(a).map((s) => { const kind = tileKind(s, me); return { id: s.id, kind, can: CAN.includes(kind), who: s.claim ? s.claim.who : "" }; });
  const done = all.filter((t) => t.kind === "graded").length, q = String(find || "").trim();
  const tiles = q ? all.filter((t) => t.id.includes(q)) : show === "all" ? all : all.filter((t) => (t.kind === "graded") === (show === "done"));
  return { tiles, counts: { left: all.length - done, done, all: all.length } };
}
// the works pointed at that can still be graded: someone may have taken or graded one since
export const pickedIds = (a, me, picked) => pickTiles(a, me, "all", "").tiles.filter((t) => t.can && (picked || []).includes(t.id)).map((t) => t.id);
// the one work a typed number means: "12" is 0012, when it can be graded
export function pickTyped(a, me, find) {
  const n = Number(String(find || "").trim());
  const hit = n > 0 ? pickTiles(a, me, "all", "").tiles.find((t) => Number(t.id) === n) : null;
  return hit && hit.can ? hit.id : null;
}
