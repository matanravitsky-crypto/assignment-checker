// Choosing a course and an assignment: the cards of the courses and the table of a course's assignments. The courses'
// pages show them, and so does every page that needs an assignment while none is chosen (chooseView).
import * as NM from "../model/index.js";
import { esc, plural } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { course, courseAsgs, courses, currentOf, isOpen, myName, period, pulledOf, S, sel, setSel, shortTitle } from "../core/state.js";
import { panel, peopleHTML } from "../core/ui.js";

function nowLine(A) {
  if (!A) return "אין עדיין הגשות בקורס";
  const c = NM.countsOf(A), at = `עכשיו ב${esc(shortTitle(A))}: `;
  if (A.empty || !c.pulled) return `${at}עוד לא נמשכו הגשות`;
  if ((A.noRubric || NM.pointsOnly(A)) && !c.graded) return `${at}נמשכו <b>${c.pulled}</b> · מחכה למכוון`;
  if (c.graded < c.pulled) return `${at}נבדקו <b>${c.graded}</b> מתוך ${c.pulled}`;
  if (c.review) return `${at}<b>${c.review}</b> מחכות לאדם · הוחזרו ${c.returned} מתוך ${c.graded}`;
  return `${at}הוחזרו <b>${c.returned}</b> מתוך ${c.graded}`;
}
// the cards of the courses in the year and semester shown
export function courseCards() {
  const list = NM.coursesIn(S.state || {}, period());
  const addCard = S.editMode ? `<button type="button" class="ccard ccard-add" data-act="course-edit-open">${ICON.plus}<b>הוספת קורס</b><span class="meta">בשנים ובסמסטרים שתבחרו</span></button>` : "";
  if (!courses().length && !S.editMode) return panel("אין קורסים", `<div class="empty"><strong>אין קורסים בתיקייה המשותפת</strong>קורס נפתח בכפתור ״עריכת קורסים״ למעלה, בתוך שנה וסמסטר.</div>`);
  if (!list.length && S.editMode) return `<div class="course-cards">${addCard}</div>`;
  if (!list.length) return panel("אין קורסים", `<div class="empty"><strong>${esc(NM.chooseLine(S.state, sel())[0])}</strong>${esc(NM.chooseLine(S.state, sel())[1])}</div>`);
  return `<div class="course-cards">${addCard}${list.map((c) => {
      const real = pulledOf(c.assignments), A = currentOf(c.id), done = real.filter(NM.finished).length;
      const works = real.reduce((n, a) => n + NM.countsOf(a).pulled, 0);
      const pen = S.editMode ? `<button type="button" class="btn secondary small ccard-pen" data-act="course-edit-open" data-edit-course="${esc(NM.courseName(c.folder))}" aria-label="עריכה: ${esc(c.name)}">${ICON.pen}עריכה</button>` : "";
      const card = `<a class="ccard" href="#course" data-course="${c.id}">
          <div><h2>${esc(c.name)}</h2>${real.length ? `<span class="meta">${plural(real.length, "הגשה אחת", "הגשות")} · ${plural(works, "עבודה אחת", "עבודות")}</span>` : ""}</div>
          <div class="now">${ICON.clock}<span>${nowLine(A)}</span></div>
          <div class="bar" title="${done} מתוך ${real.length} הגשות הסתיימו"><i style="width:${real.length ? (100 * done) / real.length : 0}%"></i></div>
          <footer><span>${real.length ? `${done} מתוך ${real.length} הגשות הסתיימו` : ""}</span><span class="link">לקורס ←</span></footer>
        </a>`;
      return S.editMode ? `<div class="ccard-box">${card}${pen}</div>` : card;
    }).join("")}</div>`;
}
// a page that needs a course or an assignment while none is chosen (after a move to a year or semester without
// them): what to pick, then the period's courses or the course's assignments to pick from
export function chooseView() {
  const [head, line] = NM.chooseLine(S.state || {}, sel()), c = course();
  return `<div class="page-head"><div><h1>${esc(head)}</h1>${line ? `<p>${esc(line)}</p>` : ""}</div></div>
    ${c ? courseTable(c, courseAsgs()) : courseCards()}`;
}
export function courseTable(c, list) {
  const rbTag = (A) => (A.empty ? `<span class="tag">—</span>` : A.noRubric ? `<span class="tag warn">אין</span>` : NM.pointsOnly(A) ? `<span class="tag warn" title="${esc(NM.POINTS_ONLY)}">ניקוד בלבד</span>` : `<span class="tag ok">יש</span>`);
  const num = (A, n) => (A.empty ? `<span class="muted">—</span>` : n);
  if (!list.length) return panel("ההגשות", `<div class="empty"><strong>ב${esc(c.name)} עוד אין מטלות בסמסטר הזה</strong>מטלות לקורס נפתחות ב״הקורסים שלי״, בכפתור ״עריכת קורסים״.</div>`);
  return `${panel("ההגשות", `<div class="table-wrap"><table><thead><tr><th>הגשה</th><th>נמשכו</th><th>מי משך</th><th>מכוון</th><th>נבדקו</th><th>מי בודק</th><th>מחכות לאדם</th><th>אושרו</th><th>הוחזרו</th><th></th></tr></thead><tbody>
      ${list.map((A) => {
        const n = NM.countsOf(A);
        return `<tr class="clickable ${A.empty ? "slot-empty" : ""}" data-asg="${A.id}">
        <td><b>${esc(A.title)}</b>${A.empty ? ` <span class="tag">עוד לא נמשכה</span>` : isOpen(A) ? ` <span class="tag ok">פתוחה</span>` : ""}${NM.integrityOf(S.integrity, A).problems.length ? `<span class="warn-mark" title="${esc(NM.integrityOf(S.integrity, A).text)}: פרטים בלוח של ההגשה" aria-label="${esc(NM.integrityOf(S.integrity, A).text)}">⚠</span>` : ""}</td>
        <td class="num">${num(A, NM.pulledText(A))}</td><td>${num(A, peopleHTML(NM.pulledBy(A, myName())))}</td><td>${rbTag(A)}</td>
        <td class="num">${num(A, n.graded)}</td><td>${num(A, peopleHTML(NM.takenBy(A, myName()), "אף אחד עוד לא לקח"))}</td>
        <td class="num">${num(A, n.review ? `<span class="warn-text">${n.review}</span>` : 0)}</td>
        <td class="num">${num(A, n.approved)}</td>
        <td class="num">${num(A, n.returned ? `${n.returned} ${n.returned >= n.graded ? "✓" : ""}` : 0)}</td>
        <td><span class="muted">${ICON.chev}</span></td></tr>`;
      }).join("")}
      </tbody></table></div>`, { lg: "course" })}`;
}

export const hooks = {
  click(t, e) {
    // a course card opens the course on its page (with ctrl it is the browser's link, to another tab)
    const card = t.closest("[data-course]");
    if (card && !(e.ctrlKey || e.metaKey || e.shiftKey)) {
      e.preventDefault();
      setSel(NM.chooseCourse(S.state, sel(), card.dataset.course));
      S.work = null;
      if (route() === "course") render(); else location.hash = "#course";
      return true;
    }
    // a row of a course's assignments goes to the assignment's board; on the board itself (chooseView) the address is already #home
    const row = t.closest("[data-asg]");
    if (!row) return false;
    setSel(NM.chooseAssignment(S.state, sel(), row.dataset.asg));
    S.work = null;
    if (route() === "home") render(); else location.hash = "#home";
    return true;
  },
};
