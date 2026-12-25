// website/new/model/access.js. Run: node tests/new_ui/model/access_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { ACCESS_JS, P } from "./data.mjs";

const inAccessJs = (text) => ACCESS_JS.includes(text.replace(/\n/g, "\\n"));
const FULL = { full: true, courses: ["Linear Algebra", "Discrete Mathematics"], people: Object.values(P), log: [] };

test("accManages: the page and its menu item only for the admin and a course manager (permissions.MANAGE)", () => {
  assert.strictEqual(NM.accManages({ role: "admin" }), true);
  assert.strictEqual(NM.accManages({ role: "manager", manages: true }), true);
  assert.strictEqual(NM.accManages({ role: "editor", manages: false }), false);
  assert.strictEqual(NM.accManages({ role: "viewer" }), false);
  assert.strictEqual(NM.accManages(null), false);  // no permissions list: no page, as on the current site
});
test("acc texts: the roles, their hints, the log's actions and every question are the current site's, word for word", () => {
  NM.ACC_OFFERED.forEach((r) => assert.ok(ACCESS_JS.includes(`"${r}"`), r));
  assert.ok(ACCESS_JS.includes(`const OFFERED = ${JSON.stringify(NM.ACC_OFFERED).replace(/,/g, ", ")};`));
  Object.values(NM.ACC_ROLE_TEXT).forEach((t) => assert.ok(inAccessJs(t), t));
  Object.entries(NM.ACC_ACTIONS).forEach(([k, v]) => assert.ok(ACCESS_JS.includes(`${k}: "${v}"`), k));
  Object.entries(NM.ROLE_NAMES).forEach(([k, v]) => assert.ok(ACCESS_JS.includes(`${k}: "${v}"`), k));
  Object.values(NM.accAsk).forEach((ask) => assert.ok(inAccessJs(ask("${name}")), ask("${name}")));
  NM.accRoleAsks({ role: "editor", courses: null }, "admin", true, "${name}")
    .concat(NM.accRoleAsks({ role: "editor", courses: null }, "manager", false, "${name}"))
    .forEach((q) => assert.ok(inAccessJs(q), q));
});
test("accPeople: the admin first, then managers, graders and viewers, as the current site orders them", () => {
  assert.deepStrictEqual(NM.accPeople({ people: [P.grader, { ...P.grader, role: "viewer" }, P.manager, P.admin] }).map((p) => p.role),
    ["admin", "manager", "editor", "viewer"]);
  assert.deepStrictEqual(NM.accPeople(null), []);
});
test("accCard: the admin may change everything of anyone but takes the admin role only from someone else", () => {
  const me = P.admin;
  const self = NM.accCard(P.admin, FULL, me);
  assert.deepStrictEqual([self.mine, self.transfer, self.forget, self.out, self.roles], [true, false, true, "remove", true]);
  const g = NM.accCard(P.grader, FULL, me);
  assert.deepStrictEqual([g.name, g.transfer, g.forget, g.rename, g.courses, g.all], ["grader", true, true, true, true, false]);
  const e = NM.accCard(P.everywhere, FULL, me);
  assert.deepStrictEqual([e.all, e.fixed, e.forget, e.out], [true, false, false, "remove"]);
});
test("accCard: a course manager sees roles only as text, a grader of every course as it is, one of another course to leave", () => {
  const view = { full: false, courses: ["Linear Algebra"] }, me = P.manager;
  const fixed = NM.accCard({ ...P.everywhere, allCourses: true, elsewhere: true }, view, me);
  assert.deepStrictEqual([fixed.fixed, fixed.courses, fixed.out, fixed.roles, fixed.transfer, fixed.forget], [true, false, "", false, false, false]);
  const shared = NM.accCard({ ...P.grader, courses: ["Linear Algebra"], elsewhere: true }, view, me);
  assert.deepStrictEqual([shared.out, shared.rename, shared.courses], ["leave", false, true]);
  const own = NM.accCard({ ...P.grader, courses: ["Linear Algebra"] }, view, me);
  assert.deepStrictEqual([own.out, own.rename], ["remove", true]);
});
test("accBody: the bodies of POST api/access are the current site's", () => {
  const e = "grader@example.com";
  assert.deepStrictEqual(NM.accBody.role(e, "manager"), { action: "change", email: e, role: "manager" });
  assert.deepStrictEqual(NM.accBody.courses(e, null), { action: "change", email: e, courses: null });
  assert.deepStrictEqual(NM.accBody.rename(e, "בודקת"), { action: "change", email: e, name: "בודקת" });
  assert.deepStrictEqual(NM.accBody.remove(e), { action: "remove", email: e });
  assert.deepStrictEqual(NM.accBody.forget(e), { action: "forget", email: e });
  assert.deepStrictEqual(NM.accBody.transfer(e), { action: "transfer", email: e });
  assert.deepStrictEqual(NM.accBody.leave(e), { action: "change", email: e, courses: [] });
  ['action: "change", email, role: value', 'action: "change", email, courses: next', 'action: "change", email, name: n.trim()',
    'action: "remove", email', 'action: "forget", email', 'action: "transfer", email', 'action: "change", email: p.email, courses: []']
    .forEach((b) => assert.ok(ACCESS_JS.includes(`{ ${b} }`), b));
});
test("accCourseClick: a chip adds or takes off one course, \"כל הקורסים\" gives them all, the last one is refused", () => {
  assert.deepStrictEqual(NM.accCourseClick(P.grader, "Linear Algebra", true).body.courses, ["Discrete Mathematics"]);
  assert.deepStrictEqual(NM.accCourseClick(P.manager, "Discrete Mathematics", true).body.courses, ["Linear Algebra", "Discrete Mathematics"]);
  assert.deepStrictEqual(NM.accCourseClick(P.everywhere, "Linear Algebra", true).body.courses, ["Linear Algebra"]);  // from all to one
  assert.strictEqual(NM.accCourseClick(P.grader, "", true).body.courses, null);
  assert.match(NM.accCourseClick(P.manager, "Linear Algebra", true).error, /לפחות קורס אחד/);
  assert.match(NM.accCourseClick(P.manager, "Linear Algebra", false).error, /הסר מהמערכת/);
  assert.deepStrictEqual(NM.accCourseClick({ ...P.manager, elsewhere: true }, "Linear Algebra", false), { leave: true });
});
test("accRoleAsks: nothing to ask on the same role; admin, a manager of every course and one's own role are asked first", () => {
  assert.strictEqual(NM.accRoleAsks(P.grader, "editor", false, "x"), null);
  assert.deepStrictEqual(NM.accRoleAsks(P.grader, "manager", false, "x"), []);
  assert.strictEqual(NM.accRoleAsks(P.everywhere, "manager", false, "x").length, 1);
  assert.strictEqual(NM.accRoleAsks(P.grader, "admin", false, "x").length, 1);
  assert.strictEqual(NM.accRoleAsks(P.admin, "editor", true, "x").length, 1);
});
test("accAddBody: the admin adds any role, a course manager only graders of their courses", () => {
  const draft = { email: " new@example.com ", name: " חדשה ", role: "manager", courses: ["Discrete Mathematics"] };
  assert.deepStrictEqual(NM.accAddBody(draft, FULL).body,
    { action: "add", email: "new@example.com", name: "חדשה", role: "manager", courses: ["Discrete Mathematics"] });
  assert.deepStrictEqual(NM.accAddBody({ ...draft, courses: [] }, FULL).body, { action: "add", email: "new@example.com", name: "חדשה", role: "manager" });
  assert.deepStrictEqual(NM.accAddBody({ ...draft, role: "admin" }, FULL).body, { action: "add", email: "new@example.com", name: "חדשה", role: "admin" });
  const mgr = { full: false, courses: ["Linear Algebra"] };
  assert.deepStrictEqual(NM.accAddBody({ ...draft, courses: [] }, mgr).body,
    { action: "add", email: "new@example.com", name: "חדשה", role: "editor", courses: ["Linear Algebra"] });
  assert.match(NM.accAddBody({ ...draft, courses: [] }, { full: false, courses: ["Linear Algebra", "Discrete Mathematics"] }).error, /לפחות קורס אחד/);
  assert.strictEqual(NM.accAddBody({ ...draft, email: "  " }, FULL), null);
});
test("accCourseBody and accLogRole: a new course with its manager only when typed; the log's role change", () => {
  assert.deepStrictEqual(NM.accCourseBody({ name: " Calculus 1 ", title: " חדו\"א ", manager: "" }), { name: "Calculus 1", title: "חדו\"א" });
  assert.deepStrictEqual(NM.accCourseBody({ name: "C", title: "T", manager: " m@example.com " }), { name: "C", title: "T", manager: "m@example.com" });
  assert.strictEqual(NM.accLogRole({ action: "change", from: "editor", to: "manager" }), "בודק תרגילים ← מנהל קורס");
  assert.strictEqual(NM.accLogRole({ action: "add", to: "editor" }), "בודק תרגילים");
  assert.strictEqual(NM.accLogRole({ action: "change", from: "editor", to: "editor" }), "");
});
test("a new course from the permissions page opens in the period being viewed", () => {
  const b = NM.accCourseBody({ name: " Calculus 1 ", title: " חדו\"א ", manager: "" }, { year: "2025-2026", semester: "B" });
  assert.strictEqual(b.year, "2025-2026"); assert.strictEqual(b.semester, "B");
  assert.deepStrictEqual(b, { name: "Calculus 1", title: "חדו\"א", year: "2025-2026", semester: "B" });
  assert.strictEqual("year" in NM.accCourseBody({ name: "C", title: "T", manager: "" }, null), false);   // no period known: as before
});

await run();
