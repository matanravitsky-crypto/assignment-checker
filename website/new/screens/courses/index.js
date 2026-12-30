// "הקורסים שלי" (#courses) and the assignments of one course (#course). The cards and the table are parts/choose.js.
import * as NM from "../../model/index.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { course, courseAsgs, S } from "../../core/state.js";
import { chooseView, courseCards, courseTable } from "../../parts/choose.js";
import { hooks as edit } from "./edit.js";

function coursesView() {
  const greeting = NM.hello(person(), S.me && S.me.name);  // signed in: "שלום, <first name>" from the permissions list
  return `<div class="page-head"><div>${greeting ? `<p class="hello">${esc(greeting)}</p>` : ""}<h1>הקורסים שלי</h1></div>
      <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${lgBtn("courses")}${S.editMode ? lgBtn("courses-edit") : ""}
        <button type="button" class="btn ${S.editMode ? "secondary" : "primary"}" data-act="courses-edit" aria-pressed="${S.editMode}">${ICON.pen}${S.editMode ? "סיום עריכה" : "עריכת קורסים"}</button></span></div>${lgBox("courses", true)}${S.editMode && !S.add ? lgBox("courses-edit", true) : ""}
    ${courseCards()}`;
}

function courseView() {
  const c = course(), list = courseAsgs();
  if (!c) return chooseView();
  return `<div class="page-head"><div><h1>${esc(c.name)}</h1></div>
      <a class="btn secondary" href="#course-settings" style="margin-inline-start:auto">${ICON.sliders}הגדרות הקורס</a></div>
    ${courseTable(c, list)}`;
}

export const hooks = [{
  views: { courses: coursesView, course: courseView },
  acts: { "courses-edit"() { S.editMode = !S.editMode; render(); } },
}, edit];
