// What is drawn around the page: the side menu, who is signed in, what is connected, and the four pickers at the top.
// Only the drawing; the clicks on them are in core/topbar.js.
import * as NM from "../model/index.js";
import { $, esc, initials } from "./html.js";
import { ICON } from "./icons.js";
import { route } from "./registry.js";
import { person } from "./session.js";
import { course, cur, S, sel, shortTitle } from "./state.js";
import { STAGES, stageTitle } from "./ui.js";

export function renderNav() {
  const A = cur(), r = route(), st = A ? NM.stageOf(A) : {}, n = A ? NM.countsOf(A) : { review: 0 };
  const item = (href, icon, text, extra = "") => `<a href="#${href}" ${r === href ? 'aria-current="page"' : ""} ${extra}>${icon}${text}</a>`;
  $("#nav").innerHTML = `${item("courses", ICON.grid, "הקורסים שלי")}
    ${A ? `${item("home", ICON.dash, "לוח בקרה")}
    <p class="nav-group">מסלול הבדיקה · ${esc(shortTitle(A))}</p>
    ${STAGES.map(([k, , href], i) => `<a href="#${href}" class="nav-stage ${st[k] === "done" ? "done" : ""}" ${r === href ? 'aria-current="page"' : ""}>
      <span class="nav-step">${st[k] === "done" ? ICON.check : `<span>${i + 1}</span>`}</span>${stageTitle(A, k).replace(" למודל", "")}
      ${k === "review" && n.review ? `<span class="nav-badge warn" title="מחכות לאדם">${n.review}</span>` : ""}</a>`).join("")}
    ${NM.sees(person(), "stats", A.courseFolder) ? item("stats", ICON.chart, "סטטיסטיקה") : ""}` : ""}
    ${course() ? `<p class="nav-group">הקורס</p>
    ${item("course", ICON.book, "ההגשות של הקורס")}
    ${item("course-settings", ICON.sliders, "הגדרות הקורס", r === "course-free" ? 'aria-current="page"' : "")}` : ""}
    <p class="nav-group">מערכת</p>
    ${NM.accManages(person()) ? item("access", ICON.users, "הרשאות") : ""}
    <a href="../#/">${ICON.chart}האתר הנוכחי</a>`;
  // who is signed in (the permissions list), with the role as the current site words it; with no list, the name of
  // this computer (GRADER_NAME) as before
  const who = person(), name = S.me && S.me.name;
  $("#me").innerHTML = who
    ? `<span class="avatar">${esc(initials(who.name || who.email))}</span><span class="me-text"><b title="${esc(who.email)}">${esc(who.name || who.email)}</b><small>${esc(NM.roleName(who))}</small></span>
    <button type="button" class="link" data-act="sign-out">התנתקות</button>`
    : `<span class="avatar">${esc(initials(name))}</span><span class="me-text"><b>${esc(NM.greeting(name))}</b><small>בודק/ת תרגילים</small></span>
    <button type="button" class="link" data-act="rename">שינוי שם</button>`;
  const s = S.state || {};
  const conn = (ok, label, text, href = "../#/", renew = false) => `<a class="conn ${ok ? "ok" : ""}" href="${href}"${renew ? ' data-act="claude-renew"' : ""}><span class="dot ${ok ? "ok" : ""}"></span><span>${label}</span><em>${text}</em></a>`;
  $("#conn").innerHTML = `${conn(!!s.root, "OneDrive", s.root ? "התיקייה נמצאה" : "לא נמצאה")}
    ${claudeRow(conn, !!NM.claudeVia(s, S.health))}
    <a class="conn cap" href="../#/"><span class="dot"></span><span>מודל</span><em>${!S.health ? "בודק…" : S.health.pullByScript && S.health.uploadByScript ? "משיכה והחזרה בסקריפט: זמין" : "משיכה והחזרה בסקריפט: צריך עדכון"}</em></a>
    <p class="proto-note">ממשק חדש: המספרים והשמירות אמיתיים. הכול נשמר באותה תיקייה, ואפשר לעבוד גם <a href="../#/">באתר הנוכחי</a>.</p>`;
}
// Claude: signed out, or its sign-in ends soon (claudeEnds: 30 days after it was made) - a click opens Claude's own page
function claudeRow(conn, on) {
  const h = S.health, ends = on && h && h.claudeEnds;
  if (ends) return conn(false, "Claude", `לחדש עד ${ends.slice(8, 10)}.${ends.slice(5, 7)}`, "#grade", true);
  if (on) return conn(true, "Claude", "מחובר", "#grade");
  return h && !h.checking ? conn(false, "Claude", "לחיצה מחברת", "#grade", true) : conn(false, "Claude", "בודק…", "#grade");
}
// התפריט בצד סגור תמיד, ונפתח רק בכפתור שלושת הקווים שלמעלה
export function menu(open) {
  $("#sidebar").classList.toggle("open", open);
  $("#menu-btn").setAttribute("aria-expanded", open);
  const s = $("#scrim");
  s.hidden = !open;
  requestAnimationFrame(() => s.classList.toggle("on", open));
}
// year, semester, course, assignment (NM.pickers, as the current site's renderPickers): written again only when they
// changed, so a reload from OneDrive does not close a list that is open now
export function renderPickers() {
  const P = NM.pickers(S.state || {}, sel());
  for (const [id, pk] of [["year-select", P.year], ["semester-select", P.semester], ["course-select", P.course], ["assignment-select", P.assignment]]) {
    const el = $("#" + id);
    const html = pk.options.map((o) => `<option value="${esc(o.value)}" ${o.selected ? "selected" : ""} ${o.placeholder ? "disabled" : ""}>${esc(o.label)}</option>`).join("");
    if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
    const picked = pk.options.find((o) => o.selected);
    if (picked && el.value !== picked.value) el.value = picked.value;
    el.disabled = pk.disabled;
  }
}

export const menuOpen = () => $("#sidebar").classList.contains("open");
