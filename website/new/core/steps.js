// "בדיקת עבודות": one item in the menu, and the bar of its four steps, which the router draws over each of their pages.
import * as NM from "../model/index.js";
import { esc } from "./html.js";
import { ICON } from "./icons.js";
import { route } from "./registry.js";
import { cur, S } from "./state.js";
import { stageTitle } from "./ui.js";

const onStep = () => NM.STEPS.includes(route());
// where the menu's item goes: on a step it stays there
export const stepHref = (A) => (onStep() ? route() : NM.stepToOpen(A, S.step && S.step.aid === A.id ? S.step.at : ""));

export function stepsHTML() {
  const A = cur();
  if (!A || !onStep()) return "";
  const r = route(), steps = NM.stepsOf(A), atWork = r === "review" && S.work && S.work.aid === A.id;   // one work is open: the room is its own
  S.step = { aid: A.id, at: r };
  return `<nav class="flow" aria-label="השלבים של בדיקת עבודות">${atWork ? "" : `<p class="flow-title">בדיקת עבודות</p>`}
    <ol>${NM.STEPS.map((k, i) => `<li><a href="#${k}" class="flow-step ${steps[k].state}" ${k === r ? 'aria-current="step"' : ""}>
      <span class="flow-mark">${steps[k].state === "done" ? ICON.check : i + 1}</span>
      <span class="flow-text"><b>${stageTitle(A, k).replace(" למודל", "")}</b><small>${esc(steps[k].note)}</small></span></a></li>`).join("")}</ol></nav>`;
}
