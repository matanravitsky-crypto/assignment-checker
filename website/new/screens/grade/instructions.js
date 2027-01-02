// The general grading instructions of every assignment, folded in "לפי מה הבדיקה הולכת". Kept in this browser under the current site's key
// (ac:instr.grade): the two sites read each other's. What is written about one assignment is the rubric page's box ("במילים שלך").
import * as NM from "../../model/index.js";
import { $, esc } from "../../core/html.js";
import { render } from "../../core/router.js";
import { S } from "../../core/state.js";
import { store } from "../../core/store.js";
import { toast } from "../../core/toast.js";

export function instrHTML() {
  const saved = store.get("instr.grade", null), text = saved != null ? saved : NM.GRADE_INSTR;
  return `<details class="instr-fold" data-fold="instr" ${S.folds.instr ? "open" : ""}><summary>הנחיות כלליות לכל המטלות <span class="muted" id="saved-grade">${saved != null ? "נשמר בדפדפן הזה" : "ברירת המחדל"}</span></summary>
      <textarea id="instr-grade" data-instr="grade" rows="9" class="instr-text" aria-label="הנחיות כלליות לכל המטלות" style="width:100%;box-sizing:border-box">${esc(text)}</textarea>
      <div class="row-end"><button class="btn ghost small" data-act="instr-reset">החזר לברירת המחדל</button></div></details>`;
}

export const hooks = {
  input(t) {
    if (t.dataset.instr !== "grade") return false;
    store.set("instr.grade", t.value);
    const saved = $("#saved-grade");
    if (saved) saved.textContent = "נשמר בדפדפן הזה";
    return true;
  },
  acts: { "instr-reset"() { store.set("instr.grade", NM.GRADE_INSTR); render(); toast("ההנחיות חזרו לברירת המחדל"); } },
};
