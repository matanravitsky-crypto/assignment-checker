// website/new/model/upload.js. Run: node tests/new_ui/model/upload_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { MAIN_APP, sub } from "./data.mjs";

const up = [sub("0001", "pulled"), sub("0002", "graded"), sub("0003", "graded"), sub("0004", "returned"), sub("0005", "graded")];

test("uploadNumbers: all / seen / sel, never returned or ungraded", () => {
  const seen = new Set(["0001", "0003", "0004"]), sel = new Set(["0002", "0004", "0001"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "all", seen, sel), ["0002", "0003", "0005"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "seen", seen, sel), ["0003"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "sel", seen, sel), ["0002"]);
});
test("uploadScopeOk: the system uploads all that is new or changed; part of the works waits for a decision", () => {
  assert.strictEqual(NM.uploadScopeOk("all"), true);
  assert.strictEqual(NM.uploadScopeOk("seen"), false);
  assert.strictEqual(NM.uploadScopeOk("sel"), false);
});
test("batchNotes: what the confirm panel says under the ZIPs (website/app.js sendPanelHTML)", () => {
  const many = Array.from({ length: 23 }, (_, i) => String(i + 1).padStart(4, "0"));
  assert.deepStrictEqual(NM.batchNotes({ not_approved: ["0001", "0002"], too_big: ["0009"], resubmitted: many }), [
    "לידיעה: על 2 עבודות מהן עוד אף אחד לא עבר.",
    "גדולות מדי ולא ייכללו: 0009",
    `הוגשו מחדש אחרי הבדיקה ולא ייכללו: ${many.slice(0, 20).join(", ")} ועוד 3`,
  ]);
  assert.deepStrictEqual(NM.batchNotes({ zips: [] }), []);
  assert.deepStrictEqual(NM.batchNotes({ not_approved: ["0001", "0002"] }, new Set(["0002"])), ["לידיעה: על עבודה אחת מהן עוד אף אחד לא עבר."]);
  assert.deepStrictEqual(NM.batchNotes({ not_approved: ["0001"] }, new Set(["0001"])), []);        // "עברתי" is a person's look too
});
test("batchLine, zipLine: the prepared batch in words, one and many", () => {
  assert.strictEqual(NM.batchLine({ files: 3, students: 3, zips: [{}], grades: 3 }), "3 קבצים של 3 סטודנטים, בקובץ ZIP אחד, ואחריהם 3 ציונים.");
  assert.strictEqual(NM.batchLine({ files: 1, students: 1, zips: [{}, {}], grades: 0 }), "קובץ אחד של סטודנט אחד, ב-2 קובצי ZIP.");
  assert.strictEqual(NM.zipLine({ count: 3, mb: 2.9 }), "3 קבצים, 2.9 MB");
  assert.strictEqual(NM.zipLine({ count: 1, mb: 0.4 }), "קובץ אחד, 0.4 MB");
});
test("sendFor, sendText, sendPct and RESUMABLE (website/app.js sendHere, sendProgressText)", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 0" };
  const job = { course: "Linear Algebra", assignment: "Assignment 0", running: true, done: 1, total: 4 };
  assert.strictEqual(NM.sendFor(job, A), true);
  assert.strictEqual(NM.sendFor({ ...job, assignment: "Assignment 1" }, A), false);
  assert.strictEqual(NM.sendFor(null, A), false);
  assert.strictEqual(NM.sendText(job), "מעלה קובץ 2 מתוך 4…");
  assert.strictEqual(NM.sendText({ ...job, done: 4 }), "מעלה קובץ 4 מתוך 4…");
  assert.strictEqual(NM.sendText({ ...job, phase: "grades" }), "מעלה את הציונים למודל…");
  assert.strictEqual(NM.sendPct(job), 25);
  assert.strictEqual(NM.sendPct({ total: 0 }), 0);
  assert.deepStrictEqual(NM.RESUMABLE, ["needs_login", "user", "error"]);
});
test("sendResume: a stopped dry run goes on as a dry run; a real upload needs the confirm panel's yes", () => {
  assert.deepStrictEqual(NM.sendResume({ batch_id: "b1", dry_run: true, stopped: "user" }), { batchId: "b1", dryRun: true, label: "המשך הבדיקה היבשה" });
  assert.deepStrictEqual(NM.sendResume({ batch_id: "b2", dry_run: false, stopped: "error" }), { batchId: "b2", dryRun: false, label: "המשך" });
  assert.strictEqual(NM.sendResume({ batch_id: "b3", stopped: "mismatch" }), null);  // a person checks Moodle first
  assert.strictEqual(NM.sendResume({ batch_id: "b4", stopped: "" }), null);
  assert.strictEqual(NM.sendResume({ stopped: "user" }), null);
  assert.strictEqual(NM.sendResume(null), null);
});
test("verifyAdvice: a table that showed N of M students is not a pass; clear Moodle's filter and run again", () => {
  const partial = { phase: "verify", message: "וידוא מול מודל: 8 מתוך 1000 קובצי משוב נמצאים אצל הסטודנט הנכון. לבדיקה: טבלת ההגשות במודל הציגה רק 8 מתוך 1000 סטודנטים (סינון או תצוגה חלקית: דורשים ציון), ולכן רוב הקבצים לא נבדקו." };
  const adv = NM.verifyAdvice(partial);
  assert.ok(adv.includes("8 מתוך 1000") && adv.includes("הסינון") && adv.includes("שוב"), adv);
  assert.strictEqual(NM.verifyAdvice({ phase: "verify", message: "וידוא מול מודל: 5 מתוך 5. אין חריגות." }), "");
  assert.strictEqual(NM.verifyAdvice(null), "");
});
test("sendText: a run of the check says it reads Moodle, not that it uploads", () => {
  assert.ok(NM.sendText({ phase: "verify", done: 0, total: 1 }).includes("קורא"));
  assert.ok(NM.sendText({ phase: "files", done: 0, total: 3 }).startsWith("מעלה קובץ 1 מתוך 3"));
  assert.strictEqual(NM.sendResume({ phase: "verify", batch_id: "", stopped: "error" }), null);
});

const MOODLE = "https://moodle.bgu.ac.il";
const askOf = (path, more = {}) => ({ bodekAsk: 7, path, method: "GET", body: null, ...more });

test("relayAsk: a question from Moodle's page for one of the script's four addresses is passed on", () => {
  assert.deepStrictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, undefined, true), { id: 7, path: "next?token=abc", post: false, body: undefined });
  assert.deepStrictEqual(NM.relayAsk(askOf("zip?name=Graded%20-%20part%2001.zip&token=abc"), MOODLE, null, true).path, "zip?name=Graded%20-%20part%2001.zip&token=abc");
  assert.deepStrictEqual(NM.relayAsk(askOf("result?token=abc", { method: "POST", body: '{"name":"x"}' }), MOODLE, "", true),
    { id: 7, path: "result?token=abc", post: true, body: '{"name":"x"}' });
  assert.strictEqual(NM.relayAsk(askOf("worksheet?token=abc", { method: "POST", body: "a,b" }), MOODLE, MOODLE, true).post, true);
  // the origin the system names (/api/health moodleOrigin) wins over the default
  assert.ok(NM.relayAsk(askOf("next?token=abc"), "https://moodle.example.com", "https://moodle.example.com", true));
});
test("relayAsk: another origin is not answered at all", () => {
  ["https://example.com", "http://moodle.bgu.ac.il", "https://moodle.bgu.ac.il.example.com", "null", "", undefined]
    .forEach((o) => assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), o, undefined, true), null, String(o)));
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, "https://moodle.example.com", true), null);
});
test("relayAsk: any other address, one that climbs (..), and anything that is not the script's question are refused", () => {
  ["state?x=1", "access?", "next", "next/../../api/access?x=1", "../access?x=1", "..%2Faccess?x=1", "next%2F..%2F..%2Faccess?x=1",
    "zip/../../state?x", "next?token=a b", "next?token=a#b", "next?token=a/b", "next?token=<x>", "NEXT?token=abc", " next?token=abc"]
    .forEach((p) => assert.strictEqual(NM.relayAsk(askOf(p), MOODLE, undefined, true), null, p));
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { bodekAsk: "7" }), MOODLE, undefined, true), null);  // not a number
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { bodekAsk: undefined }), MOODLE, undefined, true), null);
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { path: 7 }), MOODLE, undefined, true), null);
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, undefined, false), null);  // no window to answer
  [null, undefined, "next?token=abc", 7, { bodekReply: 7 }].forEach((d) => assert.strictEqual(NM.relayAsk(d, MOODLE, undefined, true), null));
});
test("relayAsk: the same addresses and the same origin as the current site's listener", () => {
  assert.ok(MAIN_APP.includes(`if (!${NM.RELAY_PATH.toString()}.test(d.path)) return;`), "website/app.js's path regex");
  assert.ok(MAIN_APP.includes(`LOCAL.health?.moodleOrigin || "${NM.MOODLE_ORIGIN}"`));
  assert.ok(MAIN_APP.includes('typeof d.bodekAsk !== "number" || typeof d.path !== "string" || !e.source'));
});
test("gradesOnly: a prepared batch with no ZIPs and grades waiting is grades only, in the current site's words", () => {
  assert.strictEqual(NM.gradesOnly({ zips: [], grades: 12 }), 12);
  assert.strictEqual(NM.gradesOnly({ grades: 3 }), 3);
  assert.strictEqual(NM.gradesOnly({ zips: [{ name: "Graded - part 01.zip" }], grades: 12 }), 0);  // the files first, the grades after
  assert.strictEqual(NM.gradesOnly({ zips: [], grades: 0 }), 0);
  assert.strictEqual(NM.gradesOnly(null), 0);
  assert.strictEqual(NM.gradesOnlyText(12), "כל העבודות הבדוקות כבר במודל. 12 ציונים יעלו עכשיו.");
  assert.ok(MAIN_APP.includes("summary: `כל העבודות הבדוקות כבר במודל. ${rep.grades} ציונים יעלו עכשיו.`"));
});

await run();
