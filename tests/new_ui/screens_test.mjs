// What must be written in the screens' files: calls that go through NA, a yes before what cannot be undone, words the person reads.
import assert from "node:assert";
import * as NM from "../../website/new/model/index.js";
import { API, SCREENS, act, code, read, run, test } from "./page.mjs";
import { ACCESS_JS, MAIN_APP, nums, sub } from "./model/data.mjs";

const subs = [sub("0001", "pulled"), sub("0002", "graded", { approved: true }), sub("0003", "graded", { reviewKind: "failed" }),
  sub("0014", "graded"), sub("0015", "returned")];
const F = (o) => nums(NM.filterWorks(subs, { filter: "all", query: "", seen: new Set(), sel: new Set(), ...o }));

test("filter all / query", () => {
  assert.strictEqual(F({}).length, 5);
  assert.deepStrictEqual(F({ query: " 001 " }), ["0001", "0014", "0015"]);
  assert.deepStrictEqual(F({ query: "0014" }), ["0014"]);
});
test("filter todo / seen", () => {
  assert.deepStrictEqual(F({ filter: "todo", seen: new Set(["0002"]) }), ["0003", "0014", "0015"]);
  assert.deepStrictEqual(F({ filter: "seen", seen: new Set(["0002", "0001"]) }), ["0001", "0002"]);
});
test("filter person / edited / sel", () => {
  assert.deepStrictEqual(F({ filter: "person" }), ["0003"]);
  assert.deepStrictEqual(F({ filter: "edited" }), ["0002"]);
  assert.deepStrictEqual(F({ filter: "sel", sel: new Set(["0014"]) }), ["0014"]);
});
test("the page calls the server only through NA, at the current site's addresses", () => {
  assert.ok(!/fetch\(/.test(SCREENS));
  ['access: () => call("api/access")', 'accessChange: (body) => post("api/access", body)', 'newCourse: (body) => post("api/courses", body)']
    .forEach((l) => assert.ok(API.includes(l), l));
  assert.ok(ACCESS_JS.includes('ctx.api("api/access")') && ACCESS_JS.includes('"api/courses"'));
});
test("the upload tab opens with an opener (the script answers through it); the pull tab, which asks nothing, keeps noopener", () => {
  assert.ok(SCREENS.includes('window.open(sc.url, "_blank");'));
  assert.ok(!/window\.open\(sc\.url,[^)]*noopener/.test(SCREENS));
  assert.ok(SCREENS.includes('window.open(s.url, "_blank", "noopener");'));
  assert.ok(MAIN_APP.includes('window.open(sc.url, "_blank");') && MAIN_APP.includes('window.open(s.url, "_blank", "noopener");'));
  assert.ok(SCREENS.includes('window.addEventListener("message"') && SCREENS.includes("NM.relayAsk(") && SCREENS.includes("NA.scriptRelay("));
});
test("grades only: the confirm panel and the stopped grades: the current site’s calls, and the hint in one line here", () => {
  ["אישור העלאת ציונים", "אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך.",
    "לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.",
    "אין ציונים חדשים להעלאה.", "מעלה את המטלה הזו עכשיו.", "העלאת הציונים נעצרה", "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים.",
    "לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.", "הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל",
    "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל.",
    'S.phase === "grades" ? "העלאת ציונים למודל"', "batchId: \"\"", "(S.batch_id || \"\")"]
    .forEach((t) => assert.ok(MAIN_APP.includes(t), "website/app.js: " + t));
  ["אישור העלאת ציונים", "הציונים נשמרים רק אם הרשימה שמודל מראה לפני השמירה היא בדיוק מה שציפינו. אחרת שום ציון לא משתנה.",
    "אין ציונים חדשים להעלאה.", "מעלה את המטלה הזו עכשיו.", "העלאת הציונים נעצרה", "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים.",
    "לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.", "הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל",
    "עולה רק מה שאישרת, למטלה הזו בלבד.",
    'job.phase === "grades" ? "העלאת ציונים למודל"', "batchId: \"\"", "(job.batch_id || \"\")"]
    .forEach((t) => assert.ok(SCREENS.includes(t), "the screens: " + t));
  assert.ok(!SCREENS.includes("לא עולים בדרך הזו"), "no text left that says the grades don't go up by the script");
});
test("sees: the same rule as the server's moodle/access.allows and the current site's website/access.js", () => {
  const PY = read("moodle", "access.py");
  assert.ok(PY.includes("course = paths.course_name(course)"), "access.allows takes a course id by its name");
  assert.ok(PY.includes('return who["role"] in ("manager", "editor") or what == "progress" or what in (who.get("sees") or ())'));
  assert.ok(PY.includes('if course is not None and who.get("courses") is not None and course not in who["courses"]:'));
  assert.ok(read("website", "access.js")
    .includes("const sees = (what) => { const m = me(); return !m || m.sees.includes(what); };"));
});
test("a viewer who does not see works gets one calm line on review, and /new never asks api/new/reviewed for them", () => {
  assert.ok(NM.NO_WORKS.startsWith("אין לך הרשאה לראות את העבודות והציונים בקורס הזה") && NM.NO_WORKS.endsWith("אפשר לבקש אותה מהאדמין או ממנהל הקורס."));
  const load = SCREENS.slice(SCREENS.indexOf("function loadReviewed(A) {"), SCREENS.indexOf("NA.reviewed({"));
  assert.ok(load.includes('if (!NM.sees(person(), "works", A.courseFolder)) return;'), "loadReviewed returns before NA.reviewed");
  const view = SCREENS.slice(SCREENS.indexOf("function reviewView() {"), SCREENS.indexOf("loadReviewed(A);", SCREENS.indexOf("function reviewView() {")));
  assert.ok(view.includes('if (!NM.sees(person(), "works", A.courseFolder)) return') && view.includes("denyBanner(NM.NO_WORKS)"),
    "the review page answers with the line before it loads anything");
  assert.strictEqual((SCREENS.match(/NA\.reviewed\(/g) || []).length, 1, "one call of api/new/reviewed, in loadReviewed");
});
test("the same picker rules as the current site (website/app.js on main)", () => {
  assert.ok(MAIN_APP.includes("const years = [...new Set(ps.map((p) => p.year))].sort();   // הישנה למעלה, החדשה למטה"));
  assert.ok(MAIN_APP.includes("const semesters = here ? Object.keys(SEM_TITLE) : [];"));
  assert.ok(MAIN_APP.includes('const SEM_TITLE = { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" };'));
  assert.ok(MAIN_APP.includes("const from = real.length ? real : D.assignments;"));  // trial courses skipped
  assert.ok(MAIN_APP.includes("const first = from.filter((a) => a.pulledAt).sort((x, y) => String(y.pulledAt).localeCompare(String(x.pulledAt)))[0]"));
  assert.deepStrictEqual(NM.SEM_TITLE, { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" });
  const HTML = read("website", "new", "index.html");
  const at = (id) => HTML.indexOf(`id="${id}"`);
  assert.ok(at("year-select") > 0 && at("year-select") < at("semester-select") && at("semester-select") < at("course-select")
    && at("course-select") < at("assignment-select"), "the pickers: year, semester, course, assignment");
  assert.ok(SCREENS.includes("NM.pickers(S.state || {}, sel())") && SCREENS.includes("NM.goToPeriod(S.state, sel(), "));
});
test("the menu: a course's pages only while a course is open, and none is open on 'הקורסים שלי'", () => {
  const nav = code("renderNav"), menu = nav.slice(nav.indexOf('$("#nav").innerHTML'), nav.indexOf("const who"));
  const always = menu.slice(0, menu.indexOf("${", menu.indexOf('item("courses"')));
  assert.ok(always.includes('item("courses"') && menu.includes('${course() ? item("home"'));
  for (const page of ['item("home"', "item(stepHref(A)", '"stats"', '"course-settings"', 'item("course"']) assert.ok(!always.includes(page) && menu.includes(page), page);
  assert.ok(menu.includes('${course() ? `<p class="nav-group">הקורס</p>'));
  assert.ok(code("pickDefaults").includes('if (route() === "courses") setSel(NM.noCourse(state, sel()))'));
});
test("'בדיקת עבודות': one item in the menu, and its four steps over each of their pages", () => {
  const nav = code("renderNav"), bar = code("stepsHTML");
  assert.ok(nav.includes("בדיקת עבודות") && !/משיכת הגשות|יצירת מכוון|סקירה והעלאה/.test(nav));
  assert.ok(SCREENS.includes("main.innerHTML = stepsHTML() + viewOf(route())();"));
  assert.ok(bar.includes('<a href="#${k}" class="flow-step') && bar.includes('aria-current="step"'));   // the whole cell is the link
  assert.ok(!/שלב \$\{no\} מתוך 4/.test(SCREENS));                          // the bar says it, not the page under it again
  for (const k of NM.STEPS) assert.ok(new RegExp(`views: \\{ ${k}: `).test(SCREENS), k);
});
test("the usage line, the chips and the activity panel are drawn by the screens", () => {
  for (const frag of ["NM.usageLine(", "NM.readyComments(", "NM.activity(", `lg: "activity"`, `data-act="chip"`, `data-act="activity-all"`]) assert.ok(SCREENS.includes(frag), frag);
  assert.strictEqual(NM.ACT_THING["chip"], undefined);   // a chip only fills the form: not gated
});
test("the statistics screen: a route, a nav item for whoever sees stats, the usage line and the 'what happens here' text", () => {
  assert.ok(/views: \{ stats: statsView \}/.test(SCREENS));
  assert.ok(SCREENS.includes(`NM.sees(person(), "stats"`));
  // the help is in the page head, which every state of the screen starts with (loading, error, no permission, empty): exactly once
  const head = code("statsView");
  const headCode = head.slice(0, head.indexOf("const head = `") + head.slice(head.indexOf("const head = `")).indexOf("`;") + 2);
  assert.ok(headCode.includes('lgBtn("stats")') && headCode.includes('lgBox("stats", true)'));
  assert.strictEqual((SCREENS.match(/lg(?:Btn|Box)\("stats"|\blg: "stats"/g) || []).length, 2);   // the head's button and box, nowhere else
  assert.ok(!head.slice(headCode.length).replace(/return `\$\{head\}/g, "").includes("lgBtn"));   // every return starts with ${head}
  assert.strictEqual((head.match(/return `\$\{head\}/g) || []).length, 5);   // the five returns: no permission, loading or error, E.error, empty, data
  assert.ok(SCREENS.includes("NM.statsTiles(") && SCREENS.includes("NM.histBars(") && SCREENS.includes("NM.topMistakes("));
  assert.ok(SCREENS.includes("NA.stats()"));
  assert.ok(!/NM\.sees\(me, "stats"/.test(SCREENS));
  assert.strictEqual(NM.sees({ role: "viewer", courses: ["Linear Algebra"], sees: ["progress"] }, "stats", "2026-2027/A/Linear Algebra"), false);
  assert.strictEqual(NM.sees({ role: "viewer", courses: ["Linear Algebra"], sees: ["progress", "stats"] }, "stats", "2026-2027/A/Linear Algebra"), true);
});
test("a tick answers on its whole row: every checkbox and radio stands inside a label", () => {
  const ticks = [...SCREENS.matchAll(/<input type="(?:checkbox|radio)"/g)];
  assert.ok(ticks.length > 15, "the pattern no longer matches how the screens draw a tick");
  for (const m of ticks) {
    const before = SCREENS.slice(Math.max(0, m.index - 400), m.index);
    assert.ok(before.lastIndexOf("<label") > before.lastIndexOf("</label>"), SCREENS.slice(m.index - 80, m.index + 120));
  }
});
test("the rubric page: nothing is required and nothing is asked before a build", () => {
  const start = code("rbStartHTML");
  assert.ok(start.includes("NM.startItems(r.materials)") && start.includes("m.advice") && start.includes("${ICON.plus}"), start);
  assert.ok(!/<input|<select|ICON\.warn/.test(start), "no number of works, no warning about what is not there");
  assert.ok(start.includes("rbImportZoneHTML(false)"), "the place to drop a rubric's file stays");
  const block = SCREENS.match(/const rbBlock = .*/)[0];
  assert.ok(block.includes(".nothing") && !/missing|ready\b/.test(block), block);
  assert.ok(!NM.startItems({}).items.some((i) => i.label.includes("פתרון")), "the official solution is not asked for");
  for (const gone of ["כמה עבודות לתת לוועדה", "עבודות במקביל", "עוד אין מכוון למטלה", "עוד אין מכוון הערות", "מכוון המרצה</label>", "data-claude", "data-key-file"]) assert.ok(!SCREENS.includes(gone), gone);
});
test("under the steps there is only what there is: no rubric = no panel, and the lecturer's key is a line only when one is there", () => {
  assert.ok(code("rubricPanel").includes('if (!rubric.length && !file) return "";'));
  assert.ok(code("keyLine").includes('if (!k) return "";') && code("keyLine").includes('data-act="key-remove"'));
  const out = code("keyRemove");
  assert.ok(out.indexOf("confirm(NM.KEY_REMOVE_CONFIRM)") > -1 && out.indexOf("confirm(") < out.indexOf("NA.officialKey("), out);
});
test("the grading page holds the general instructions, and says nothing about a model to choose", () => {
  const basis = code("basisHTML");
  assert.ok(basis.includes("instrHTML()") && !basis.includes("<dt>Claude</dt>") && act("instr-reset"));
});
// source-level pin (a UI test is not practical in Node): no stale acknowledgement may survive a change of the questions or points
test("#details: every path that drops the prompt goes through detDrop, which also clears sumTick and ack; the sheet list shows the file", () => {
  const helper = SCREENS.match(/function detDrop\(\) \{([^}]*)\}/);
  assert.ok(helper, "detDrop exists");
  for (const f of ["prompt = null", "ack = null", "sumTick = false"]) assert.ok(helper[1].includes(f), f);
  const rest = SCREENS.replace(helper[0], "");
  assert.strictEqual(/\.prompt = null/.test(rest), false, "a path sets prompt = null by itself");
  assert.ok(code("detRows").includes("detDrop()"), "other rows in the form drop a question that was asked about the old ones");
  for (const a of ["details-add-q", "details-del-q", "details-reset"]) assert.ok(act(a).includes("detRows("), a);
  assert.ok(act("details-ack-no").includes("detDrop()"));
  assert.ok(SCREENS.includes("${esc(s.file)}"), "the sheet's file name is listed");
});
test("the course settings page: a panel of proposals, with the manager's two buttons and everyone else's waiting line, saved through the server's accept", () => {
  const tab = code("csSettingsHTML");
  assert.ok(tab.includes("${csProposalsHTML()}") && tab.indexOf("${csProposalsHTML()}") < tab.indexOf("${csLearnedHTML(E)}"), "above the rules");
  const html = code("csProposalsHTML");
  for (const t of ["הצעות לכללים", "להוסיף לכללים", "לא עכשיו", "NM.WAITING_FOR_MANAGER", "NM.proposalLine(p)", "NM.learnedMay(person(), folder)", "data-lp-text", 'lg: "csProposals"']) assert.ok(html.includes(t), t);
  const manager = html.slice(html.indexOf("const act = may"), html.indexOf("NM.WAITING_FOR_MANAGER"));
  assert.ok(manager.includes('data-act="lp-accept"') && manager.includes('data-act="lp-dismiss"'), "the buttons are the manager's branch only");
  assert.ok(!html.slice(html.indexOf("NM.WAITING_FOR_MANAGER")).includes('data-act="lp-accept"'), "the waiting line has none");
  assert.ok(SCREENS.includes("csProposals: [\"הצעות לכללים\""), "its מה קורה כאן");
  const answer = code("lrnAct");
  assert.ok(answer.includes("NA.learnedAct(folder, id, accept ? \"accept\" : \"dismiss\", text)"), "the server decides");
  assert.ok(answer.indexOf("csDirtyOf(E)") > -1 && answer.indexOf("csDirtyOf(E)") < answer.indexOf("NA.learnedAct"), "never over a form with unsaved changes");
  assert.ok(answer.includes("r.skillsBehind") && answer.includes("csFresh(r.settings)"), "the rules list and the skills-behind line follow an accept");
  assert.ok(act("lp-accept").includes("proposal") && act("lp-dismiss").includes("proposal") && code("proposal").includes("lrnAct(") && /  input\(t\) \{[^}]*t\.dataset\.lpText/.test(SCREENS) && SCREENS.includes("p.question ?"));
  const view = code("courseSettingsView");
  assert.ok(view.includes("if (!S.lrn[folder]) lrnLoad(folder);"), "the proposals are loaded by the view too, not only with a fresh form");
});
test("the rubric screen: the approved phase builds (with the first-publish note and a yes), the delivered phase only says it updates at approval", () => {
  assert.ok(SCREENS.includes("${rbSkillHTML(r, true)}") && SCREENS.includes("${rbSkillHTML(r, false)}"), "approved builds, delivered does not");
  const fn = code("rbSkillHTML");
  assert.ok(/approved\n\s+\? `<button/.test(fn) || fn.includes("const button = approved"), "the button only in the approved phase");
  assert.ok(fn.includes("NM.publishNote(s)"), "a first publish says what it writes, a published skill says nothing");
  assert.ok(fn.includes("NM.SKILL_AT_APPROVAL") && fn.includes("NM.publishLabel(s)"));
  assert.ok(SCREENS.includes("NM.publishAsk(") && SCREENS.includes("if (ask && !confirm(ask)) return;"), "a yes before a first publish");
  assert.ok(SCREENS.includes('data-act="rb-publish"') && act("rb-publish").includes("rbPublish()") && SCREENS.includes("NA.publish(A)"));
  assert.ok(SCREENS.includes("NM.publishNote(r.skill)") && SCREENS.includes("data-skill-rubric") && SCREENS.includes("NM.skillsBehindLine(E.skillsBehind)"));
});
test("the tex panel shows in the start and approve phases, with its two buttons, a yes dialog before the install and a poll while a job runs", () => {
  assert.ok(SCREENS.includes('const TEX_PHASES = ["start", "approve"]'));
  assert.ok(SCREENS.includes('TEX_PHASES.includes(phase) ? rbTexHTML(r, phase === "start")'));
  ["tex-check", "tex-install"].forEach((a) => assert.ok(SCREENS.includes(`data-act="${a}"`) && act(a), a));
  assert.ok(SCREENS.includes('kind === "install" && !confirm(NM.TEX_INSTALL_ASK)'));      // the install asks first
  assert.ok(code("stillRuns").includes("NM.texBusy(r.tex)") && code("rbRead").includes("stillRuns(S.rb.data, phase)"));                                // and the page reads again while a job runs
  assert.ok(SCREENS.includes("NA.texInstall()") && SCREENS.includes("NA.texCheck()"));
  assert.ok(code("rbTexHTML").includes("NM.texLine(t)"));
});
test("the approve screen wires the table, the gates, the points dialog and the discard", () => {
  assert.ok(SCREENS.includes("NA.saveTable(") && SCREENS.includes("NA.approve(") && SCREENS.includes("NA.openDraft(") && SCREENS.includes("NA.discard("));
  assert.ok(SCREENS.includes("NM.approveGates(") && SCREENS.includes("NM.pointsAsk(") && SCREENS.includes("NM.tableTotals("));
  assert.ok(SCREENS.includes("אישור המכוון ובניית סקיל הבדיקה") && SCREENS.includes("זריקת הטיוטה") && SCREENS.includes("פתיחה לעריכה") && SCREENS.includes("אישור כמו שהוא"));
  assert.ok(SCREENS.includes("pc.count") && SCREENS.includes("e.data.pointsChange"));                       // a 409 with the count is sent again with it
  assert.ok(API.includes("confirmPoints"));
});
test("the questions' screen wires the cards, the blocks of ten, the answers, my own question and the two foot buttons", () => {
  for (const f of ["NA.dilemmas(", "NA.decideDilemma(", "NA.addDilemma(", "NA.removeDilemma(", "NA.rubricQuestions(", "NM.dilemmaBlock(", "NM.dilemmaAnswers(", "NM.hasDefault(", "NM.dilemmaCounts(", "NM.scopeLabel(", "NM.sourceLabel("]) assert.ok(SCREENS.includes(f), f);
  for (const t of ["NM.dilemmaSeen(d)", "תשובה אחרת", "אם לא עונים", "להציע לכל הקורס", "שמירת התשובות", "שאלה משלי", "דלג לאישור", "המשך ל-5 העבודות"]) assert.ok(SCREENS.includes(t), t);
  assert.ok(SCREENS.includes('NA.setStep(A, btn.dataset.step)') || SCREENS.includes("NA.setStep(A, step)"));
  assert.ok(API.includes("api/new/rubric/dilemmas") && API.includes('action: "decide"') && API.includes('action: "add"') && API.includes('action: "remove"'));
});
test("answers picked and not saved are saved before the page moves on, and before more questions are asked", () => {
  assert.ok(/await dlKeep\(A\);[^\n]*\n\s*await smKeep\(A\);[^\n]*\n\s*const got = await NA\.setStep/.test(code("goStep")), code("goStep"));
  assert.ok(code("dlMore").indexOf("dlKeep(A)") < code("dlMore").indexOf("NA.rubricQuestions(A)"));
  assert.ok(code("rbUnsaved").includes("NM.dilemmaAnswers("));
});
test("resume is gated like start: Claude Code of this computer (rbRunBlock), and no material", () => {
  const resume = act("rb-resume");
  assert.ok(resume.includes("rbRunBlock()"), resume);
  const html = code("rbInterruptedHTML");
  assert.ok(html.includes("rbRunBlock()") && html.includes('data-act="rb-resume" ${block ? "disabled"'), html);
  assert.ok(/const rbBlock = [^\n]*rbRunBlock\(\)/.test(SCREENS));            // the one check, shared by start and resume
});
test("the build screens wire the start, the yes dialog with the cost, the follow, the stop and the resume", () => {
  for (const f of ["NA.rubricBuild(", "NA.rubricStop(", "NM.buildAsk(", "NM.buildY(", "NM.jobLine(", "NM.interruptedWhy(", "NM.oldBuildRefusal(", "RUBRIC_POLL_MS"]) assert.ok(SCREENS.includes(f), f);
  for (const t of ["בניית מכוון", "להמשיך מאיפה שנעצר", "עצירה", "data-act=\"rb-build\"", "data-act=\"rb-resume\"", "data-act=\"rb-stop\""]) assert.ok(SCREENS.includes(t), t);
  const go = SCREENS.match(/const rbBuild = [\s\S]*?\n};/)[0];
  assert.ok(go.indexOf("confirm(") > -1 && go.indexOf("confirm(") < go.indexOf("NA.rubricBuild("), go);           // the yes first
  assert.strictEqual(NM.denied({ role: "editor", can: ["grade"] }, "build").includes("אין לך הרשאה לבנות מכוון"), true);
  assert.strictEqual(NM.denied({ role: "editor", can: ["rubric"] }, "build"), "");
  assert.ok(API.includes("api/new/rubric/build") && API.includes("confirm: true") && API.includes("api/new/rubric/stop"));
});
test("the screens wire the remarks, the round with its yes dialog, the ticked patches and the work's checkbox", () => {
  for (const f of ["NA.addRemark(", "NA.rubricRound(", "NA.acceptPatches(", "NM.roundAsk(", "NM.patchLine(", "NM.patchesLeft(", "NM.remarkBody(", "rbRemarksHTML(r)"]) assert.ok(SCREENS.includes(f), f);
  for (const t of ["לכנס את הוועדה", "החלת התיקונים שסומנו", "ההערה לא טובה? ללמד את המערכת", "רק במטלה הזו", "לכל הקורס", "הוספת הערה", "data-rm-tick", "data-rm-pick"]) assert.ok(SCREENS.includes(t), t);
  const round = code("rmRound");
  assert.ok(round.indexOf("confirm(NM.roundAsk") > -1 && round.indexOf("confirm(NM.roundAsk") < round.indexOf("NA.rubricRound("), round);     // the yes first
  const save = code("saveNote"), teach = code("teaching"), del = code("deleteNote");
  assert.ok(teach.includes('NM.remarkBody(A, d, "review")') && teach.includes("NM.teachBody(A,") && teach.includes("number: s.id"), teach);   // this assignment's rubric, or the whole course
  assert.ok(save.includes("saveWork(d, savedLine(A, s, list), remarks)") && save.includes("teaching(A, s, list)"), save);
  assert.ok(del.includes("teaching(A, s,") && /\), remarks\);\s*\}/.test(del), del);          // deleting a note teaches too
  // saveWork queues the remark after a saved edit AND after a partly saved one (EditIncomplete 409), never drops it
  const sw = code("saveWork");
  assert.strictEqual((sw.match(/remarks\.forEach\(\(x\) => rmQueueAdd\(x\)\)/g) || []).length, 2, sw);
  // the queue is durable (localStorage via store), whole bodies (number, source), resent on opening the rubric screen and by a button
  const q = read("website", "new", "parts", "remark-queue.js");
  assert.ok(q.includes('store.set("pendingRemarks"') && q.includes("NA.addRemark(b)") && q.includes("NA.teach(b)") && q.includes("NM.pendingAfterSend(") && q.includes("NM.pendingAdd("), q);
  assert.ok(SCREENS.includes("rmFlush(true).then(() => rbRead(A))") && SCREENS.includes('data-act="rm-flush"') && !SCREENS.includes("sendEditRemark"));
  assert.ok(API.includes("api/new/rubric/remark") && API.includes("api/new/rubric/round") && API.includes("api/new/rubric/patches") && API.includes("confirm: true"));
  assert.ok(!/RUBRIC\s*\+/.test(API));
});
test("jobLine and the api: an import has its own wording and calls", () => {
  assert.ok(NM.jobLine({ phase: "import" }).includes("מתמללים"));
  assert.ok(NM.jobLine({ phase: "lint" }).length > 0);
  assert.ok(API.includes('"api/new/rubric/import"') && API.includes('"api/new/rubric/import-text"') && API.includes("confirm: true"));
});
test("the screens: the import zone is gated on Claude Code, a file and an unsaved text belong to their assignment, and a delivered import offers a new import", () => {
  assert.ok(/const rbImportBlock = \(\) => \(readyStep\(\)\.step !== "ok"/.test(SCREENS));
  assert.ok(/rbImportBlock\(\) \|\| !confirm\(/.test(SCREENS), "the click is refused before the yes dialog when Claude Code is not ready");
  assert.ok(/S\.rb\.imp && S\.rb\.imp\.aid !== A\.id\) S\.rb\.imp = null/.test(SCREENS), "rbLoad drops another assignment's file and text");
  assert.ok(/S\.rb\.imp = null; S\.rb\.stopAsked = false/.test(SCREENS), "rbForget drops them");
  assert.ok(/S\.rb\.imp\.aid === S\.rb\.aid/.test(SCREENS), "the text is dirty only for its own assignment");
  assert.ok(/r\.imported \? rbReimportHTML\(r, true\) : rbReopenHTML\(r, true\)/.test(SCREENS) && /r\.imported \? rbReimportHTML\(r, false\)/.test(SCREENS));
});
test("sampleRunState: an interrupted run (not finished, no error, not stopped, no job here) says so", () => {
  const S = (sv, job) => NM.sampleRunState(sv, job);
  assert.strictEqual(S(null, null), "none");
  assert.strictEqual(S({ count: 0 }, { kind: "samples", running: false, error: "no draft" }), "error");    // refused before any run file
  assert.strictEqual(S({ count: 0, error: "no Moodle id" }, null), "error");
  assert.strictEqual(S({ at: "t", finished: true }, null), "done");
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "samples", running: true }), "running");
  assert.strictEqual(S({ at: "t", finished: false }, null), "interrupted");                     // a crash or a closed laptop
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "round", running: false }), "interrupted");
  assert.strictEqual(S({ at: "t", finished: false, error: "x" }, null), "error");
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "samples", running: false, error: "quota" }), "error");
  assert.strictEqual(S({ at: "t", finished: false, stopped: true }, null), "stopped");
  assert.strictEqual(S({ at: "t", finished: true, touched: true }, { kind: "samples", running: false, error: "touched" }), "touched");
  assert.ok(/NM\.sampleRunState\(/.test(SCREENS) && SCREENS.includes("הריצה נקטעה"), "the screen says an interrupted run was cut");
});
test("the rounds of five works: a work opens with a remark under every question, and the next round takes the remarks with it", () => {
  assert.ok(SCREENS.includes('samples: { title: "הוועדה עוברת על 5 עבודות", lg: "rubricSamples", body: (r) => rbSamplesHTML(r) }'));
  assert.ok(/NM\.remarkBody\(A, [^)]*, "sample"\)/.test(SCREENS), "a remark from a work is sent with source sample");
  const run = SCREENS.match(/const smRun = [\s\S]*?\n};/)[0];
  assert.ok(run.indexOf("confirm(NM.samplesAsk(") > -1 && run.indexOf("confirm(") < run.indexOf("NA.rubricNext("), "the run starts only after the yes");
  assert.ok(run.includes("await smKeep(A)") && run.includes("await rmKeep(A)"), "what is typed and was not added goes too");
  assert.ok(run.includes("if (ids.length) await NA.rubricNext(A, ids);") && run.includes("else await NA.rubricSamples(A, next);"));
  const page = code("rbSamplesHTML");
  for (const f of ["NM.roundLabel(", "changesHTML(r)", "rmListHTML(r)", "rmAddHTML(", "התוצאה טובה, לאישור"]) assert.ok(page.includes(f), f);
  assert.ok(!/samples\/pdf|samples\/file/.test(SCREENS), "the marked PDF of a sample is never asked for");
});
test("the screens: the stale panel is in the grade view and in the approved phase, and nothing regrades before the yes", () => {
  assert.ok(/rubricStale: \(a, model\) => call\(withQ\("api\/new\/rubric\/stale"/.test(API), "NA.rubricStale is a GET of the stale address");
  assert.ok((SCREENS.match(/stalePanelHTML\(/g) || []).length >= 3, "defined once, used in the grade view and the approved phase");
  assert.ok(/NA\.rubricStale\(/.test(SCREENS));
  assert.ok(/NA\.regrade\(/.test(SCREENS), "the regrade goes through the existing regrade route");
  assert.ok(!/NA\.rubricStale\([^)]*\)\s*\.then\([^)]*NA\.regrade/.test(SCREENS), "a fetch of the stale state never starts a regrade");
  assert.ok(/staleConfirm|S\.stale\.confirm/.test(SCREENS) && act("stale-yes").includes("regradeGo(ids)"), "the yes button goes to regradeGo");
});
test("a rubric button the page enables again after a key stays off for a person who may not press it", () => {
  for (const [a, typed] of [["imp-save", "impTyped"], ["rb-approve", "impTyped"], ["sm-remark", "smTyped"], ["rm-add", "rmTyped"]]) {
    assert.ok(new RegExp(`NM\\.actDenied\\((person\\(\\)|me), "${a}"\\)`).test(code(typed)), a);
  }
});
test("staleKeep: the last answer of the same assignment stays on screen while the next one is read", () => {
  const prev = { aid: "c2a0", sig: "s1", data: { older: ["0003"] } };
  assert.deepStrictEqual(NM.staleKeep(prev, "c2a0"), { older: ["0003"] });
  assert.strictEqual(NM.staleKeep(prev, "c2a1"), null, "never another assignment's");
  assert.strictEqual(NM.staleKeep(null, "c2a0"), null);
  assert.strictEqual(NM.staleKeep({ aid: "c2a0", data: null }, "c2a0"), null);
  assert.ok(/NM\.staleNeeds\(S\.stale/.test(SCREENS) && /NM\.staleKeep\(S\.stale/.test(SCREENS) && /data: keep, error: NA\.describeError/.test(SCREENS), "loadStale uses them");
  assert.ok(/T\.error\) return `<section[^`]*\$\{esc\(T\.error\)\}/.test(SCREENS), "a failed read is said in the panel");
  assert.ok(!/T\.loading \|\|/.test(SCREENS.slice(SCREENS.indexOf("function stalePanelHTML"), SCREENS.indexOf("function stalePanelHTML") + 600)), "the panel is not hidden while it loads");
});
test("the approved phase wires the calibration panel, its disabled state and the yes before the call", () => {
  const html = code("rbCalibrationHTML");
  assert.ok(html.includes("NM.calibrationState(c, r.job)") && html.includes('data-act="rb-calibrate"') && html.includes("לכיול ←"), html);
  assert.ok(html.includes('st !== "ready"') && html.includes('st === "open"') && html.includes("NM.CALIBRATE_COST") && html.includes("rb-calibration-line"), "disabled until ready, with the cost line");
  const run = code("rbCalibrate");
  assert.ok(run.indexOf("confirm(NM.calibrateAsk(c))") > -1 && run.indexOf("confirm(NM.calibrateAsk(c))") < run.indexOf("NA.rubricCalibrate(A)"), run);   // the yes first
  assert.ok(act("rb-calibrate").includes("rbCalibrate()") && SCREENS.includes("${rbCalibrationHTML(r)}"));
  assert.ok(/rubricCalibrate: \(A\) => post\("api\/new\/rubric\/calibrate", \{[^}]*confirm: true \}\)/.test(API), "the call always carries the yes");
  assert.ok(SCREENS.includes("כיול מ-N") === false && SCREENS.includes("rubricApproved") && SCREENS.includes("<b>כיול</b>"), "the screen's מה קורה כאן mentions it");
});

await run();
