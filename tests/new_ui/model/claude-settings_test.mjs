// website/new/model/claude-settings.js. Run: node tests/new_ui/model/claude-settings_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { A8 } from "./data.mjs";

test("the instructions and Claude: the shapes website/app.js keeps (ac:instr.grade a string, ac:claude the whole object)", () => {
  assert.deepStrictEqual(NM.claudeOf(null), { model: "claude-opus-5-5", parallel: 5, sendSolution: true });
  const saved = { model: "claude-sonnet-5-5", parallel: 3, sendSolution: false };
  assert.deepStrictEqual(NM.claudeWith(saved, "parallel", 8), { model: "claude-sonnet-5-5", parallel: 8, sendSolution: false });
  assert.deepStrictEqual(NM.claudeWith(null, "model", "claude-haiku-5-5"), { model: "claude-haiku-5-5", parallel: 5, sendSolution: true });
  assert.deepStrictEqual(NM.claudeWith(saved, "sendSolution", true), { ...saved, sendSolution: true });
  assert.deepStrictEqual(Object.keys(NM.claudeWith(null, "parallel", 2)).sort(), ["model", "parallel", "sendSolution"]);
  assert.strictEqual(NM.parallelOf("7"), 7);
  assert.strictEqual(NM.parallelOf("0"), 1);
  assert.strictEqual(NM.parallelOf("50"), 20);
  assert.deepStrictEqual(NM.GRADE_MODELS, ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]);
  // what "בדוק" sends from them (gradeBody): the same keys, read the same way
  const b = NM.gradeBody(A8, ["0001"], { claude: NM.claudeWith(null, "parallel", 2), instr: "הנחיה" });
  assert.deepStrictEqual([b.model, b.parallel, b.sendSolution, b.instructions], ["claude-opus-5-5", 2, true, "הנחיה"]);
});

await run();
