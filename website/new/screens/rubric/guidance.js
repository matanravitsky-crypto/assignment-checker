// "במילים שלך": what the team writes about this assignment (POST api/new/rubric/guidance). It goes to whoever builds the
// rubric, to the grading and to the assignment's skill. Inside the step "מכוון חדש" before a build, beside the rubric after it.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";
import { rbDo } from "./engine.js";

const savedOf = () => (S.rb.data && S.rb.data.guidance) || { text: "", level: "" };
const now = (A) => ({ ...savedOf(), ...(S.guide[A.id] || {}) });
export const guideOpen = (A) => NM.guideDirty(savedOf(), S.guide[A.id]);
const statusHTML = (A) => {
  const g = savedOf(), theirs = S.guide[A.id] && S.guide[A.id].theirs;
  if (theirs) return `<span class="warn-text">${esc(theirs)}</span>`;
  return guideOpen(A) ? `<span class="warn-text">עוד לא נשמר</span>` : g.at ? `<span class="muted">נשמר · ${esc(g.by || "")}, ${esc(when(g.at))}</span>` : "";
};
export function guideHTML(A) {
  const g = now(A), no = mayNot("build"), busy = S.rb.busy;
  return `<fieldset class="plain-set rb-guide" ${no ? "disabled" : ""}>
    <div class="field"><label for="rb-guide">במילים שלך</label>
      <textarea id="rb-guide" rows="5" maxlength="${esc(g.max || 5000)}" placeholder="מה חשוב במטלה הזו, על מה לא מורידים, ואיפה להיות גמישים בציון">${esc(g.text)}</textarea></div>
    ${NM.noGrade(A) ? "" : `<div class="row-start rb-flex"><span id="rb-flex-l">גמישות בניקוד</span><div class="seg" role="group" aria-labelledby="rb-flex-l">${NM.GUIDE_LEVELS.map(([k, name, say]) =>
      `<button type="button" data-act="guide-level" data-level="${k}" aria-pressed="${g.level === k}" title="${esc(say)}">${esc(name)}</button>`).join("")}</div></div>`}
    <div class="rb-acts"><button class="btn secondary small" data-act="guide-save" ${busy || !guideOpen(A) ? "disabled" : ""}>${busy === "guide" ? ICON.spin : ICON.check}שמור</button><span id="rb-guide-state" role="status">${statusHTML(A)}</span></div>
  </fieldset>`;
}
export const guidePanel = (A) => panel("ההנחיות שלך למטלה", `<div class="panel-body">${guideHTML(A)}</div>`, { lg: "rubricGuidance" });

// saves what was typed; an answer that someone else saved meanwhile keeps the draft, shows theirs and waits for another press.
// A build calls it first, so what is in the box is what the committee reads
export async function guideKeep(A) {
  if (!guideOpen(A)) return "";
  try {
    const got = await NA.saveGuidance(NM.guideBody(A, savedOf(), S.guide[A.id]));
    delete S.guide[A.id];
    if (S.rb.aid === A.id && S.rb.data) S.rb.data.guidance = got.guidance;
    return NM.guideSaved(got.skill);
  } catch (e) {
    const theirs = e.data && e.data.guidance;
    if (theirs && S.rb.data) {
      S.rb.data.guidance = theirs;
      S.guide[A.id] = { ...S.guide[A.id], theirs: `${theirs.by || "מישהו"} שמר/ה בינתיים: "${theirs.text}". שמירה שלך תחליף.` };
    }
    throw e;
  }
}
const change = (patch) => { const A = cur(); if (A) S.guide[A.id] = { ...(S.guide[A.id] || {}), ...patch }; return A; };

export const hooks = {
  unsaved: () => Object.keys(S.guide).some((id) => S.rb.aid === id && guideOpen({ id })),
  gone() { for (const id of Object.keys(S.guide)) if (!asg(id)) delete S.guide[id]; },
  input(t) {                                                // the field keeps its focus: only the button and the line follow
    if (t.id !== "rb-guide") return false;
    const A = change({ text: t.value }), go = $('[data-act="guide-save"]'), line = $("#rb-guide-state");
    if (A && go) go.disabled = !guideOpen(A) || !!S.rb.busy;
    if (A && line) line.innerHTML = statusHTML(A);
    return true;
  },
  acts: {
    "guide-level"(btn) { change({ level: btn.dataset.level }); render(); },
    "guide-save"() { rbDo("guide", async (A) => { const say = await guideKeep(A); if (say) toast(say); }); },
  },
};
