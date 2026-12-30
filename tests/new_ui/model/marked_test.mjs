// A work as the student gets it: where boxes and notes stand on the marked pages, and moving them (model/marked.js).
import assert from "node:assert/strict";
import * as NM from "../../../website/new/model/index.js";

const info = NM.markedFrom({ v: "k", sizes: [[595, 842], [845, 842], [595, 842]], first: 1, shares: [1, 0.7, 1],
  spots: { 0: [720, 100, 980, 160] }, places: [{ page: 1, x: 10, y: 20 }, null], boxes: true, moves: true });
assert.equal(info.n, 3);
assert.deepEqual([1, 2, 3].map((p) => NM.workPage(info, p)), [0, 1, 2]);
assert.equal(NM.shareOf(info, 1), 0.7);
assert.equal(NM.shareOf(info, 2), 1);
assert.equal(NM.shareOf(info, 9), 1);
// no marked file, or an answer that is not one
assert.equal(NM.markedFrom({ sizes: [] }).n, 0);
assert.equal(NM.markedFrom(null).n, 0);

// the box of a page with a margin is on the student's part of it, and comes back as it was
const box = { x0: 500, y0: 300, x1: 1000, y1: 340 };
assert.deepEqual(NM.toMarked(box, 0.7), { x0: 350, y0: 300, x1: 700, y1: 340 });
assert.deepEqual(NM.fromMarked(NM.toMarked(box, 0.7), 0.7), box);

// the note: where the file says, or where it was moved here; [] (back to the system's place) is not known before the save
assert.deepEqual(NM.noteSpot(info, 0, 1, null), { x0: 720, y0: 100, x1: 980, y1: 160 });
assert.deepEqual(NM.noteSpot(info, 0, 1, { at: [1000, 200, 1200, 260] }), { x0: 700, y0: 200, x1: 840, y1: 260 });
assert.deepEqual(NM.noteSpot(info, 0, 1, { at: [] }), { x0: 720, y0: 100, x1: 980, y1: 160 });
assert.equal(NM.noteSpot(info, 5, 1, null), null);

// the box: as it was drawn (fitted to the writing after the save), and as it was changed here
const fitted = { ...info, drawn: { 0: [490, 295, 1000, 340] } };
assert.deepEqual(NM.markBox(info, 0, box, 1, null), { x0: 350, y0: 300, x1: 700, y1: 340 });
assert.deepEqual(NM.markBox(fitted, 0, box, 2, null), { x0: 490, y0: 295, x1: 1000, y1: 340 });
assert.deepEqual(NM.markBox(fitted, 0, box, 2, { box }), box);
assert.deepEqual(NM.markBox(fitted, undefined, box, 2, null), box);   // a note of my own

// a move keeps the size and stays inside; the corner never makes it smaller than a word
assert.deepEqual(NM.moveBox(box, -100, 50), { x0: 400, y0: 350, x1: 900, y1: 390 });
assert.deepEqual(NM.moveBox(box, 900, 900), { x0: 500, y0: 960, x1: 1000, y1: 1000 });
assert.deepEqual(NM.moveBox(box, -900, -900), { x0: 0, y0: 0, x1: 500, y1: 40 });
assert.deepEqual(NM.moveBox({ x0: 0, y0: 0, x1: 300, y1: 50 }, 900, 0, 700), { x0: 400, y0: 0, x1: 700, y1: 50 });
assert.deepEqual(NM.sizeBox(box, -900, -900), { x0: 500, y0: 300, x1: 525, y1: 318 });
assert.deepEqual(NM.sizeBox({ x0: 100, y0: 100, x1: 200, y1: 150 }, 50, 20), { x0: 100, y0: 100, x1: 250, y1: 170 });

// the crop: a quarter of the page at its left top corner, and at its right bottom one
assert.deepEqual(NM.cropOf({ x0: 0, y0: 0, x1: 500, y1: 500 }), { size: "200% 200%", position: "0% 0%" });
assert.deepEqual(NM.cropOf({ x0: 500, y0: 750, x1: 1000, y1: 1000 }), { size: "200% 400%", position: "100% 100%" });
assert.deepEqual(NM.cropOf({ x0: 0, y0: 0, x1: 1000, y1: 1000 }), { size: "100% 100%", position: "0% 0%" });

// ---------- a moved note is a change like any other: it waits, is saved with the rest, and follows the note ----------
const sub = { id: "0001", q: [10], marks: [{ page: 1, x0: 100, y0: 200, x1: 300, y1: 240, text: "חסר נימוק", part: "1", deduct: 2 }] };
const a = { courseFolder: "c", folder: "f", rubric: [{ label: "1", points: 10 }] };
const moved = { ...NM.newEdit(sub, 0), box: { x0: 120, y0: 200, x1: 320, y1: 240 }, at: [400, 500, 700, 540] };
assert.equal(NM.editChanged(NM.newEdit(sub, 0)), false);
assert.equal(NM.editMoved(moved) && NM.editChanged(moved), true);
const body = NM.reviewBody(a, sub, NM.draftFrom(a, [moved], ""));
assert.deepEqual(body.marks, [{ i: 0, x0: 120, y0: 200, x1: 320, y1: 240, was: [100, 200, 300, 240], at: [400, 500, 700, 540] }]);
assert.deepEqual(body.points, [10]);
// only the note was moved: the box goes as it is. [] gives the note back to the system
const back = NM.reviewBody(a, sub, NM.draftFrom(a, [{ ...NM.newEdit(sub, 0), at: [] }], ""));
assert.deepEqual(back.marks, [{ i: 0, x0: 100, y0: 200, x1: 300, y1: 240, was: [100, 200, 300, 240], at: [] }]);
// the work changed meanwhile: the move goes to the same note of it
const now = { ...sub, marks: [{ ...sub.marks[0], text: "אחרת" }, sub.marks[0]] };
assert.deepEqual(NM.rebaseEdits(now, [moved]).kept.m1.at, [400, 500, 700, 540]);
console.log("marked: all passed");
