// website/new/model/page.js. Run: node tests/new_ui/model/page_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("lowered: an index is written low on the screen, and only in math", () => {
  assert.strictEqual(NM.lowered("$L_1$ מול $v_{12}+a_n=x_{ij}$, _1 בשם_1"), "$L₁$ מול $v₁₂+aₙ=x_{ij}$, _1 בשם_1");
  assert.strictEqual(NM.lowered("$\\max_index$"), "$\\max_index$");
  assert.strictEqual(NM.lowered(null), "");
});

test("mathReady: the shapes Claude writes that plain-math.js does not draw", () => {
  assert.strictEqual(NM.mathReady("$(3,6)=\\frac32(2,4)$"), "$(3,6)=\\frac{3}{2}(2,4)$");
  assert.strictEqual(NM.mathReady("$\\frac{7-z}{4}$ $\\vec{v}$ $\\vec{AB}$"), "$\\frac{7-z}{4}$ $v\u20d7$ $AB$");
  assert.strictEqual(NM.mathReady("$\\begin{pmatrix}1 & 2\\\\3 & 4\\end{pmatrix}$"), "$(1, 2; 3, 4)$");
  assert.strictEqual(NM.mathReady(null), "");
});
test("fieldSelector: a field without an id is found again by its data", () => {
  assert.strictEqual(NM.fieldSelector({ tagName: "TEXTAREA", dataset: { dlOther: "d4" } }), 'textarea[data-dl-other="d4"]');
  assert.strictEqual(NM.fieldSelector({ tagName: "INPUT", type: "radio", value: "1", dataset: { dlPick: "d4" } }), 'input[data-dl-pick="d4"][value="1"]');
  assert.strictEqual(NM.fieldSelector({ tagName: "INPUT", dataset: { k: 'a"b\\c' } }), 'input[data-k="a\\"b\\\\c"]');
  assert.deepStrictEqual([NM.fieldSelector({ tagName: "BUTTON", dataset: { act: "x" } }), NM.fieldSelector({ tagName: "INPUT", dataset: {} }), NM.fieldSelector(null)], ["", "", ""]);
});

await run();
