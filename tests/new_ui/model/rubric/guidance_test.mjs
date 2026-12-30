// What the team writes about one assignment: when there is something to save, what is sent, and what is said after it.
import assert from "node:assert/strict";
import * as NM from "../../../../website/new/model/index.js";

const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 6" };
const saved = { text: "דרך נכונה מספיקה", level: "", by: "שירה", at: "2026-12-30T20:00:00", max: 5000 };

assert.equal(NM.guideDirty(saved, undefined), false, "nothing typed");
assert.equal(NM.guideDirty(saved, { text: " דרך נכונה מספיקה \n" }), false, "the same words with spaces around them");
assert.equal(NM.guideDirty(saved, { text: "אחר" }), true);
assert.equal(NM.guideDirty(saved, { level: "lenient" }), true);
assert.equal(NM.guideDirty(null, { text: "", level: "" }), false);
assert.deepEqual(NM.guideBody(A, saved, { level: "strict" }),
  { course: A.courseFolder, assignment: A.folder, text: "דרך נכונה מספיקה", level: "strict", at: saved.at });
assert.deepEqual(NM.guideBody(A, null, { text: "חדש" }), { course: A.courseFolder, assignment: A.folder, text: "חדש", level: "", at: null });
assert.deepEqual(NM.GUIDE_LEVELS.map(([k]) => k), ["", "lenient", "normal", "strict"]);
assert.match(NM.guideSaved("building"), /הסקיל.*נבנה/);
assert.match(NM.guideSaved("later"), /לבנות שוב/);
assert.match(NM.guideSaved(""), /נשמרו/);
console.log("all passed");
