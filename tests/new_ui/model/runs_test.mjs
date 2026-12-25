// website/new/model/runs.js. Run: node tests/new_ui/model/runs_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("runBlock: one run of an assignment at a time (website/app.js stageButton busy)", () => {
  assert.strictEqual(NM.runBlock("grade", { pull: true }), "רצה עכשיו משיכה של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("pull", { upload: true }), "רצה עכשיו העלאה למודל של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("upload", { grade: true }), "רצה עכשיו בדיקה של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("grade", { grade: true }), "");  // its own run: the page shows it
  assert.strictEqual(NM.runBlock("grade", {}), "");
});
test("pullOwner: someone else's pull is theirs to show, mine or nobody's is null (owners.pull, key \"<slot>:pull\")", () => {
  const A = { owners: { pull: { who: "יוסי", at: "2026-12-05T10:00:00" }, return: { who: "דנה" } } };
  assert.deepStrictEqual(NM.pullOwner(A, "מתן"), { who: "יוסי", at: "2026-12-05T10:00:00" });
  assert.strictEqual(NM.pullOwner(A, "יוסי"), null);
  assert.strictEqual(NM.pullOwner({ owners: { return: { who: "דנה" } } }, "מתן"), null);
  assert.strictEqual(NM.pullOwner({}, "מתן"), null);
  assert.strictEqual(NM.pullOwner(null, "מתן"), null);
});
test("returnOwner: someone else's return keeps its button with them (website/app.js ownerOf)", () => {
  const A = { owners: { return: { who: "דנה", at: "2026-12-21T10:00:00" }, pull: { who: "יוסי", at: "x" } } };
  assert.deepStrictEqual(NM.returnOwner(A, "מתן"), { who: "דנה", at: "2026-12-21T10:00:00" });
  assert.strictEqual(NM.returnOwner(A, "דנה"), null);
  assert.strictEqual(NM.returnOwner({ owners: { pull: { who: "יוסי" } } }, "מתן"), null);
  assert.strictEqual(NM.returnOwner({}, "מתן"), null);
});

await run();
