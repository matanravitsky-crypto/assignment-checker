// The pieces every screen is built from: a panel, the head of a stage, a list of steps, a banner.
import * as NM from "../model/index.js";
import { lgBox, lgBtn } from "./help.js";
import { esc } from "./html.js";
import { ICON } from "./icons.js";
import { S } from "./state.js";

export const STAGES = [
  ["pull", "משיכת הגשות", "pull"],
  ["rubric", "יצירת מכוון", "rubric"],
  ["grade", "בדיקה וציון", "grade"],
  ["review", "סקירה והעלאה למודל", "review"],
];
export const KIND = { done: "done", now: "todo", wait: "" };  // NM.stageOf → the data-state of the site's stage card
export const panel = (title, body, { lg, meta = "", end = "", cls = "" } = {}) => `<section class="panel ${cls}">
    <div class="panel-head"><h3>${title}</h3>${meta ? `<span class="meta">${meta}</span>` : ""}<span class="end" style="display:flex;gap:8px;align-items:center">${end}${lg ? lgBtn(lg) : ""}</span></div>
    ${lg ? lgBox(lg) : ""}${body}</section>`;

// the name of a stage in this assignment, and a section's level: "רק הערות, בלי ציון" (model/levels.js)
export const stageTitle = (A, k) => (k === "grade" && NM.noGrade(A) ? "בדיקה והערות" : STAGES.find((x) => x[0] === k)[1]);
export const levelHTML = (p, max) => { const l = NM.levelOf(p, max); return l ? `<span class="lvl ${l}" title="${NM.LEVELS[l][1]}"><span aria-hidden="true">${NM.LEVELS[l][0]}</span><span class="sr">${NM.LEVELS[l][1]}</span></span>` : `<span class="muted">—</span>`; };

// the cost of grading so far (state.usage = dashboard/usage.summary): one line, an API equivalent and not a bill
export const usageHTML = () => { const t = NM.usageLine(S.state && S.state.usage); return t ? `<p class="usage-line">${ICON.chart}<span>${esc(t)}</span></p>` : ""; };

// the prototype's stage head (heroHTML), and the steps under it
export function heroHTML(no, title, desc, kind, side, lg) {
  return `<section class="stage-hero" data-state="${kind}">
      <span class="stage-mark lg ${kind === "done" ? "done" : ""}">${kind === "done" ? ICON.check : no}</span>
      <div class="sh-text"><p class="sh-kicker">שלב ${no} מתוך 4 &nbsp;${lgBtn(lg)}</p><h1>${title}</h1><p>${desc}</p></div>
      <div class="sh-side">${side}</div>
    </section>${lgBox(lg, true)}`;
}
export function runStepsHTML(label, steps) {
  return `<ol class="run-steps" aria-label="${label}">${steps.map(([t, st, note], i) => `<li class="${st}">
      <span class="rs-icon">${st === "done" ? ICON.check : st === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span>
      <span class="rs-text"><b>${t}</b><small>${esc(note || (st === "done" ? "הושלם" : st === "running" ? "רץ עכשיו…" : "ממתין"))}</small></span></li>`).join("")}</ol>`;
}
// who did how many ("מתן 12", "אורי 8"): NM.pulledBy, NM.takenBy. `none`: what to say when nobody did
export const peopleHTML = (list, none = "—") => (list.length ? `<span class="who-n">${list.map((p) => `<span class="claim ${p.mine ? "mine" : ""}">${p.mine ? "את/ה" : esc(p.who)} <b class="num">${p.n}</b></span>`).join("")}</span>`
  : `<span class="muted">${esc(none)}</span>`);
export const blockBanner = (why) => (why ? `<div class="banner">${ICON.spin}<div>${esc(why)}</div></div>` : "");
// an action that is not theirs (mayNot): one line on the page, where its buttons are
export const denyBanner = (why) => (why ? `<div class="banner perm-note" role="note">${ICON.warn}<div>${esc(why)}</div></div>` : "");
// a yes counts only this long after its question was shown: a double click on the button before it is not an answer
export const YES_WAIT_MS = 600;
