// The "מה קורה כאן" button and box of a panel: lgBtn(key) and lgBox(key), with the words of core/help-texts.js.
// The clicks on them are in core/topbar.js.
import { LG } from "./help-texts.js";
import { ICON } from "./icons.js";
import { S } from "./state.js";

export const lgOpen = (k) => S.logicAll || !!S.logicOpen[k];
export const lgBtn = (k) => `<button type="button" class="lg-btn" data-logic="${k}" aria-expanded="${lgOpen(k)}">${ICON.q}מה קורה כאן</button>`;
export const lgBox = (k, loose = false) => !lgOpen(k) ? "" : `<div class="lg-box ${loose ? "loose" : ""}">
    <h4>${ICON.q}${LG[k][0]}: מה קורה כאן</h4><ul>${LG[k][1].map((t) => `<li>${t}</li>`).join("")}</ul></div>`;
