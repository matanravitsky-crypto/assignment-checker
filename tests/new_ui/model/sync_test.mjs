// website/new/model/sync.js. Run: node tests/new_ui/model/sync_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { SYNC_A0, SYNC_COURSE, sub } from "./data.mjs";

const syncState = (statuses, extra = []) => ({
  courses: [{ id: "c1", name: "אלגברה לינארית", folder: SYNC_COURSE }],
  assignments: [
    { id: "c1a0", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: SYNC_A0, title: "הגשה 0 - קבוצות ומספרים מרוכבים",
      subs: statuses.map((st, i) => sub(String(i + 1).padStart(4, "0"), st)) },
    { id: "c1a2", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: "Assignment 2", title: "Assignment 2", empty: true, subs: [] },
    ...extra,
  ],
});
const prevState = syncState(["pulled", "pulled", "pulled", "pulled", "pulled", "pulled"]);
const nextState = syncState(["graded", "graded", "returned", "pulled", "pulled", "pulled"]);
const ODRUN = { synced: null, running: true, started: false, signin: false, pending: null, pendingFiles: [] };  // the test server's answer

test("syncLines: what each assignment gained since the state we held (the words of syncChanges in website/app.js), and OneDrive's word last", () => {
  const lines = NM.syncLines(prevState, nextState, { onedrive: ODRUN });
  assert.strictEqual(lines[0], "הגשה 0 - קבוצות ומספרים מרוכבים, אלגברה לינארית: נבדקו 3 (קודם 0), הוחזרו 1 (קודם 0)");
  assert.ok(lines.some((l) => l.includes("נבדקו 3")));
  assert.strictEqual(lines.length, 2);
  assert.ok(lines[lines.length - 1].includes("OneDrive"));
  assert.strictEqual(NM.syncLines(prevState, prevState, { onedrive: ODRUN }).length, 1);  // nothing changed: OneDrive's line only
});
test("syncLines: an assignment that was not there counts from 0, an empty slot never shows, and the first sync (nothing held) shows no changes", () => {
  const grown = syncState(["pulled", "pulled"], [{ id: "c1a1", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: "Assignment 1 - Vectors",
    title: "הגשה 1 - וקטורים", subs: [sub("0001", "pulled"), sub("0002", "pulled"), sub("0003", "pulled")] }]);
  const small = { ...grown, assignments: grown.assignments.filter((a) => a.id !== "c1a1") };
  const lines = NM.syncLines(small, grown, { onedrive: ODRUN });
  assert.deepStrictEqual(lines.slice(0, -1), ["הגשה 1 - וקטורים, אלגברה לינארית: נמשכו 3 (קודם 0)"]);
  assert.strictEqual(NM.syncLines(null, nextState, { onedrive: ODRUN }).length, 1);
});
test("syncLines: the OneDrive line says what oneDriveNotes of website/app.js says, all in one line", () => {
  const last = (od) => { const l = NM.syncLines(prevState, prevState, { onedrive: od }); assert.strictEqual(l.length, 1); return l[0]; };
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 0 }), "האפליקציה של OneDrive רצה ומחוברת, וכל הקבצים של המחשב הזה כבר בענן.");
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 2, pendingFiles: ["a/b.csv"] }),
    "2 קבצים מהמחשב הזה עוד לא עלו ל-OneDrive (למשל a/b.csv). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.");
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 1, pendingFiles: ["x.csv"] }),
    "קובץ אחד מהמחשב הזה עוד לא עלה ל-OneDrive (למשל x.csv). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.");
  assert.strictEqual(last({ ...ODRUN, synced: false }), "התיקייה במחשב הזה היא עותק מקומי ולא תיקייה של OneDrive: מה שאחרים בצוות עושים לא מגיע אליה לבד.");
  assert.strictEqual(last({ ...ODRUN, running: false }), "OneDrive לא רץ במחשב ולא הצלחתי להפעיל אותו. מפעילים אותו מתפריט התחל ולוחצים שוב על סנכרון.");
  const both = last({ ...ODRUN, signin: true, started: true });
  assert.ok(both.includes("חיבור OneDrive BGU") && both.includes("הפעלתי אותו"));
  assert.strictEqual(last(ODRUN), "מצב OneDrive במחשב הזה לא ידוע.");  // the test server: nothing to say
  assert.strictEqual(NM.syncLines(prevState, prevState, {}).length, 1);  // an answer with no OneDrive part
  assert.strictEqual(NM.syncWarn({ onedrive: { ...ODRUN, synced: false } }), true);
  assert.strictEqual(NM.syncWarn({ onedrive: { ...ODRUN, synced: true, pending: 0 } }), false);
});

test("not connected: the old numbers are never called up to date, and every page says so by itself", () => {
  const rep = { onedrive: { ...ODRUN, synced: true, connected: false, pending: 0 } };
  const [line] = NM.syncLines(prevState, prevState, rep);
  assert.ok(line.includes("עלולים להיות ישנים") && !line.includes("רצה ומחוברת"));
  assert.strictEqual(NM.syncWarn(rep), true);
  assert.ok(NM.syncTitle(0, rep).includes("לא מחובר") && NM.syncTitle(3, rep).includes("לא מחובר"));
  assert.strictEqual(NM.syncTitle(0, { onedrive: { connected: true } }), "הכול מעודכן: המספרים במסך זהים לתיקיית OneDrive");
  assert.strictEqual(NM.syncTitle(1, {}), "מטלה אחת התעדכנה מתיקיית OneDrive");
  assert.strictEqual(NM.offlineBox(false).warn, true);
  assert.strictEqual(NM.offlineBox(true), null);
  assert.strictEqual(NM.offlineBox(null), null);   // a Mac, or a system from before this: not known is not a warning
  // a sign-in that is needed is the reason, and is said alone
  assert.ok(!NM.syncLines(prevState, prevState, { onedrive: { ...rep.onedrive, signin: true } })[0].includes("מפעילים מחדש"));
});

await run();
