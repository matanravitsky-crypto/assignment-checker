// website/new/model/note-draft.js. Run: node tests/new_ui/model/note-draft_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

const A = { rubric: [{ label: "1", points: 10 }, { label: "2", points: 20 }] };
const mark = (over) => ({ page: 1, x0: 100, y0: 100, x1: 300, y1: 150, text: "חסר נימוק", part: "1", deduct: 2, ...over });
const sub = { q: [8, 15], marks: [mark(), mark({ page: 2, part: "2", text: "טעות חישוב", deduct: 5 })] };

test("newEdit: a note as it is, and what it was", () => {
  assert.deepStrictEqual(NM.newEdit(sub, 1), { key: "m1", i: 1, text: "טעות חישוב", deduct: 5, was: { text: "טעות חישוב", deduct: 5, page: 2, part: "2" } });
  assert.strictEqual(NM.newEdit(sub, 7), null);
  assert.strictEqual(NM.newEdit(null, 0), null);
});
test("editChanged: words, points or a remark; other spaces are the same words; an open note is not a change", () => {
  const e = NM.newEdit(sub, 0);
  assert.strictEqual(NM.editChanged(e), false);
  assert.strictEqual(NM.editChanged({ ...e, text: "חסר   נימוק " }), false);
  assert.strictEqual(NM.editChanged({ ...e, text: "אחר" }), true);
  assert.strictEqual(NM.editChanged({ ...e, text: "" }), true);        // an emptied note was changed: closing it says so
  assert.strictEqual(NM.editChanged({ ...e, deduct: 1.5 }), true);
  assert.strictEqual(NM.editChanged({ ...e, rm: { on: true, text: "" } }), false);
  assert.strictEqual(NM.editChanged({ ...e, rm: { on: true, text: "השורה חסרה במכוון" } }), true);
  assert.strictEqual(NM.editChanged(null), false);
  const mine = { key: "new1", add: { page: 1 }, text: "", qi: 0, deduct: 0 };
  assert.strictEqual(NM.editChanged(mine), false);
  assert.strictEqual(NM.editChanged({ ...mine, text: "יפה" }), true);
});
test("another note is opened in the middle: the first one waits, and one with no change is just closed", () => {
  const first = { ...NM.newEdit(sub, 0), text: "אחר" }, kept = NM.parkEdit({}, first);
  assert.deepStrictEqual(Object.keys(kept), ["m0"]);
  assert.deepStrictEqual(NM.parkEdit({}, NM.newEdit(sub, 0)), {});
  assert.deepStrictEqual(NM.parkEdit(kept, NM.newEdit(sub, 0)), {});   // put back as it was: nothing waits
  const open = { ...NM.newEdit(sub, 1), deduct: 4 };
  assert.deepStrictEqual(NM.pendingEdits(kept, open).map((e) => e.key), ["m0", "m1"]);
  assert.deepStrictEqual(NM.pendingEdits(kept, NM.newEdit(sub, 1)).map((e) => e.key), ["m0"]);
  assert.deepStrictEqual(NM.pendingEdits(kept, { ...first, text: "שלישי" }).map((e) => e.text), ["שלישי"]);
  assert.deepStrictEqual(NM.pendingEdits(undefined, null), []);
});
test("newKey: every note of my own has a key of its own", () => {
  assert.strictEqual(NM.newKey({}, null), "new1");
  assert.strictEqual(NM.newKey({ new1: {} }, { key: "new2" }), "new3");
});
test("draftFrom: all the changes in one body of POST api/review", () => {
  const list = [{ ...NM.newEdit(sub, 0), deduct: 1 }, { key: "new1", add: { page: 2, x0: 1, y0: 2, x1: 3, y1: 4 }, text: "יפה", qi: 1, deduct: 0 }, { ...NM.newEdit(sub, 1), remove: true }];
  const d = NM.draftFrom(A, list, "משוב");
  assert.deepStrictEqual(d, { edits: { 0: { text: "חסר נימוק", deduct: 1 }, 1: { remove: true } }, adds: [{ page: 2, x0: 1, y0: 2, x1: 3, y1: 4, text: "יפה", part: "2", deduct: 0 }], feedback: "משוב" });
  const items = NM.markItems(sub, d);
  assert.deepStrictEqual(items.map((x) => (x.add ? "add" : x.remove ? `-${x.i}` : x.i)), [0, "-1", "add"]);
});
test("badEdit: the first note that cannot be saved, and why", () => {
  const e = NM.newEdit(sub, 0), mine = { key: "new1", add: { page: 1 }, text: "יפה", qi: -1, deduct: 0 };
  assert.strictEqual(NM.badEdit(A, [e]), null);
  assert.deepStrictEqual(NM.badEdit(A, [e, { ...e, key: "m1", text: "  " }]), { key: "m1", why: "empty" });
  assert.deepStrictEqual(NM.badEdit(A, [mine]), { key: "new1", why: "question" });
  assert.deepStrictEqual(NM.badEdit(A, [{ ...mine, text: "" }]), { key: "new1", why: "empty-add" });
  assert.strictEqual(NM.badEdit(A, [{ ...e, text: "", remove: true }]), null);
});
test("rebaseEdits: the work changed meanwhile, and what was typed moves to the same note of it", () => {
  const typed = { ...NM.newEdit(sub, 1), text: "טעות סימן", rm: { on: true, text: "להוסיף שורה" } }, mine = { key: "new1", add: { page: 1 }, text: "יפה", qi: 0, deduct: 0 };
  const now = { marks: [mark({ text: "הערה חדשה" }), mark(), mark({ page: 2, part: "2", text: "טעות  חישוב", deduct: 3 })] };
  const { kept, lost } = NM.rebaseEdits(now, [typed, mine]);
  assert.deepStrictEqual(Object.keys(kept).sort(), ["m2", "new1"]);
  assert.strictEqual(kept.m2.i, 2);
  assert.strictEqual(kept.m2.text, "טעות סימן");
  assert.strictEqual(kept.m2.rm.text, "להוסיף שורה");
  assert.strictEqual(kept.m2.was.deduct, 3);
  assert.deepStrictEqual(lost, []);
});
test("rebaseEdits: a note that is gone, or is there twice, is not guessed: its words are given back", () => {
  const typed = { ...NM.newEdit(sub, 0), text: "אחר" };
  for (const marks of [[], [mark(), mark()], [mark({ page: 3 })], [mark({ part: "2" })]]) {
    const { kept, lost } = NM.rebaseEdits({ marks }, [typed]);
    assert.deepStrictEqual(kept, {});
    assert.strictEqual(lost.length, 1);
    assert.ok(NM.lostWords(lost).includes('"אחר"'));
  }
  assert.strictEqual(NM.lostWords([]), "");
  assert.strictEqual(NM.lostWords([{ ...NM.newEdit(sub, 0), deduct: 0 }]), "");   // only points: there are no words to give back
});
run();
