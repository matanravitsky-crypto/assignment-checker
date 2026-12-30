// The sections of the open work (website/new/model/sections.js). Run: node tests/new_ui/model/sections_test.mjs
import assert from "node:assert/strict";
import * as NM from "../../../website/new/model/index.js";

const A = { rubric: ["2א", "2ב", "3א", "3ב"].map((label) => ({ label, points: 5 })) };
const note = (part, page, y0) => ({ page, m: { part, y0 } });
const places = [{ page: 1, x: 0, y: 100 }, { page: 1, x: 0, y: 600 }, null, null];
const notes = [note("2ב", 1, 700), note("3א", 3, 400), note("3א", 2, 500), note("3 א", 2, 200)];
const rows = NM.sectionRows(A, { q: [5, 3, 0, null], notes, seen: ["2א", "שאלה שנמחקה"], places });

// where a section is: where its answer begins; else its first note; else nowhere
assert.deepEqual(rows.map((r) => [r.page, r.y]), [[1, 100], [1, 600], [2, 200], [0, 0]]);
assert.deepEqual(rows.map((r) => r.count), [0, 1, 3, 0]);
assert.deepEqual(rows.map((r) => r.lost), [false, true, true, false]);
// a mark of a section that is no longer in the rubric counts for nothing
assert.deepEqual(rows.map((r) => r.done), [true, false, false, false]);
assert.ok(NM.sectionRows(A, { whole: true }).every((r) => r.done), "a finished work: every section");
assert.deepEqual(NM.sectionRows({}), []);

// what comes next: the one after this, around to the first; never the one that is open
assert.equal(NM.nextLeft(rows, -1).label, "2ב");
assert.equal(NM.nextLeft(rows, 1).label, "3א");
assert.equal(NM.nextLeft(rows, 3).label, "2ב");
const one = rows.map((r) => ({ ...r, done: r.i !== 2 }));
assert.equal(NM.nextLeft(one, 2), null);
assert.deepEqual([NM.sectionStep(rows, -1).mark, NM.sectionStep(rows, -1).to.label], [null, "2ב"]);
assert.deepEqual([NM.sectionStep(rows, 0).mark, NM.sectionStep(rows, 0).to.label], [null, "2ב"], "marked already: only goes on");
assert.deepEqual([NM.sectionStep(rows, 1).mark.label, NM.sectionStep(rows, 1).to.label], ["2ב", "3א"]);
assert.deepEqual([NM.sectionStep(one, 2).mark.label, NM.sectionStep(one, 2).to], ["3א", null], "the last one");

// what is being read: the last that begins above the line
assert.equal(NM.sectionAt({ 0: 300, 1: 900 }, 200), -1);
assert.equal(NM.sectionAt({ 0: 100, 1: 900 }, 200), 0);
assert.equal(NM.sectionAt({ 0: -800, 1: 150, 2: 2000 }, 200, 0), 1);
assert.equal(NM.sectionAt({ 0: 100, 1: 120 }, 200, 0), 0, "two that begin side by side: the open one stays");
assert.equal(NM.sectionAt({ 1: 150 }, 200, 3), 1, "the open one is on no page");

// what is left is said only to whoever started
assert.equal(NM.leftLine(rows), "נשארו 3 סעיפים שעוד לא סימנת: 2ב, 3א, 3ב.");
assert.equal(NM.leftLine(one), "נשאר סעיף אחד שעוד לא סימנת: 3א.");
assert.equal(NM.leftLine(rows.map((r) => ({ ...r, done: false }))), "");
assert.equal(NM.leftLine(rows.map((r) => ({ ...r, done: true }))), "");
const many = Array.from({ length: 8 }, (_, i) => ({ i, short: String(i), done: i === 0 }));
assert.equal(NM.leftLine(many), "נשארו 7 סעיפים שעוד לא סימנת: 1, 2, 3, 4, 5 ועוד 2.");
console.log("sections: all passed");
