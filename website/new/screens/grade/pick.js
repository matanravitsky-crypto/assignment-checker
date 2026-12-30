// "מה לבדוק עכשיו": a number of works, or the ones pointed at on the map of all the works of the assignment.
import * as NM from "../../model/index.js";
import { $, esc, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { cur, myName, S } from "../../core/state.js";
import { store } from "../../core/store.js";
import { panel } from "../../core/ui.js";
import { gradeGo } from "./run.js";

const mapOf = (A) => (S.grade.map && S.grade.map.aid === A.id ? S.grade.map : (S.grade.map = { aid: A.id, show: "left", find: "", picked: [] }));

// whose works the number takes: mine that wait, then free ones, picked by the server's order of claims
function planLine(I) {
  const n = NM.gradeCount(S.grade.count, I.canTake), more = Math.max(0, n - I.myLeft.length);
  return !more ? "מתוך העבודות שכבר שלך." : I.myLeft.length ? `${plural(I.myLeft.length, "אחת כבר שלך", "כבר שלך")}, ${plural(more, "אחת פנויה", "פנויות")} באקראי.` : "עבודות פנויות, באקראי.";
}
function tileHTML(t, on) {
  const say = `${t.id}: ${t.kind === "held" ? `אצל ${t.who}` : NM.TILE_TEXT[t.kind]}`;
  if (t.kind === "graded") return `<a class="gt graded" href="#review" data-copy-open="${esc(t.id)}" title="${esc(say)}. לחיצה פותחת אותה בסקירה">${esc(t.id)}</a>`;
  return `<button type="button" class="gt ${t.kind}" data-act="grade-tile" data-id="${esc(t.id)}" aria-pressed="${on}" title="${esc(say)}" ${t.can ? "" : "disabled"}>${esc(t.id)}</button>`;
}
// idle: no run of this assignment here (while one runs the map only shows what is done); why: what stops "בדוק" now, "" when it may start
export function pickPanelHTML(A, I, idle, why) {
  const M = mapOf(A), me = myName(), { tiles, counts } = NM.pickTiles(A, me, M.show, M.find), picked = idle ? NM.pickedIds(A, me, M.picked) : [];
  if (!counts.all) return "";
  const max = idle ? I.canTake : 0, n = max ? NM.gradeCount(S.grade.count, max) : 0, off = why ? `disabled title="${esc(why)}"` : "";
  const count = max ? `<div class="gp-row"><label class="team-count">כמה לבדוק <input type="number" id="grade-count" min="1" max="${max}" value="${n}"></label>
      <div class="chips">${NM.gradeChips(max).map((c) => `<button type="button" class="chip" data-grade-chip="${c}" aria-pressed="${c === n}">${c === max ? `הכול (${c})` : c}</button>`).join("")}</div>
      <button class="btn ${picked.length ? "secondary" : "primary"}" data-act="grade-go" ${off}>${ICON.grade}<span id="grade-go-n">בדוק ${n}</span></button>
      <span class="hint" id="grade-plan">${planLine(I)}</span></div>` : "";
  // under the map: the works never move while someone points at them
  const chosen = picked.length ? `<div class="gp-row gp-picked" role="status"><b>${picked.length === 1 ? `נבחרה עבודה ${esc(picked[0])}` : picked.length <= 8 ? `נבחרו ${esc(picked.join(", "))}` : `נבחרו ${picked.length} עבודות`}</b>
      <button class="btn primary" data-act="grade-picked" ${off}>${ICON.grade}${picked.length === 1 ? "בדוק אותה" : `בדוק ${picked.length} עבודות`}</button>
      <button class="btn ghost" data-act="grade-tiles-clear">ביטול הבחירה</button></div>` : "";
  return panel("מה לבדוק עכשיו", `<div class="panel-body">${count}
      <div class="gp-row"><span class="team-count">${max ? "או לוחצים על עבודה" : "העבודות"}</span>
        <input type="search" id="grade-find" inputmode="numeric" placeholder="מספר עבודה" aria-label="חיפוש עבודה לפי מספר" value="${esc(M.find)}">
        <div class="chips" role="group" aria-label="אילו עבודות להציג">${NM.PICK_SHOWS.map(([k, t]) => `<button type="button" class="chip" data-act="grade-show" data-show="${k}" aria-pressed="${!M.find && M.show === k}">${t} ${counts[k]}</button>`).join("")}</div></div>
      <div class="gt-map" id="grade-map">${tiles.map((t) => tileHTML(t, picked.includes(t.id))).join("") || `<p class="hint">${M.find ? "אין עבודה עם המספר הזה." : M.show === "left" ? "אין עבודות שמחכות." : "עוד לא נבדקו עבודות."}</p>`}</div>
      ${chosen}
    </div>`, { lg: "gradePick", meta: `<b class="num">${counts.done}</b> מתוך <b class="num">${counts.all}</b> נבדקו` });
}

// how many, typed: the button, the line beside it and the chips follow the number with no new drawing
function countTyped(t) {
  S.grade.count = Math.max(1, parseInt(t.value, 10) || 1);
  store.set("gradeCount", S.grade.count);
  const A = cur(), n = Math.min(S.grade.count, Number(t.max) || S.grade.count);
  const go = $("#grade-go-n"), plan = $("#grade-plan");
  if (go) go.textContent = `בדוק ${n}`;
  if (A && plan) plan.textContent = planLine(NM.gradeInfo(A, myName()));
  document.querySelectorAll("[data-grade-chip]").forEach((c) => c.setAttribute("aria-pressed", Number(c.dataset.gradeChip) === n));
}
const toggle = (M, id) => { M.picked = M.picked.includes(id) ? M.picked.filter((x) => x !== id) : [...M.picked, id]; };
let scrolled = 0;                                           // where the map was, kept over a drawing of the page
const withMap = (change) => { const A = cur(); if (A) { change(mapOf(A), A); render(); } };

export const hooks = {
  start() { S.grade.count = store.get("gradeCount", 100); },     // what this computer chose last (the current site's key)
  beforeDraw() { scrolled = $("#grade-map")?.scrollTop || 0; },
  drawn() { const map = $("#grade-map"); if (map) map.scrollTop = scrolled; },
  click(t) {
    const chip = t.closest("[data-grade-chip]");
    if (!chip) return false;
    S.grade.count = Number(chip.dataset.gradeChip);
    store.set("gradeCount", S.grade.count);
    render();
    return true;
  },
  // Enter: in the number, "בדוק"; in the search, the work typed is picked (or let go)
  key(e) {
    if (e.key !== "Enter" || !["grade-count", "grade-find"].includes(e.target.id)) return false;
    e.preventDefault();
    if (e.target.id === "grade-count") { const go = $('[data-act="grade-go"]'); if (go && !go.disabled) gradeGo(); return true; }
    withMap((M, A) => { const id = NM.pickTyped(A, myName(), M.find); if (id) { toggle(M, id); M.find = ""; } });
    return true;
  },
  input(t) {
    if (t.id === "grade-count") { countTyped(t); return true; }
    if (t.id === "grade-find") { withMap((M) => { M.find = t.value; $("#grade-map").scrollTop = 0; }); return true; }
    return false;
  },
  acts: {
    "grade-go": () => { gradeGo(); },
    "grade-tile": (btn) => withMap((M) => toggle(M, btn.dataset.id)),
    "grade-tiles-clear": () => withMap((M) => { M.picked = []; }),
    "grade-show": (btn) => withMap((M) => { M.show = btn.dataset.show; M.find = ""; $("#grade-map").scrollTop = 0; }),
    "grade-picked"() {
      const A = cur(), ids = A ? NM.pickedIds(A, myName(), mapOf(A).picked) : [];
      if (ids.length) gradeGo(ids);
    },
  },
};
