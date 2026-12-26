// website/new/model/people.js. Run: node tests/new_ui/model/people_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { ME } from "./data.mjs";

test("greeting", () => {
  assert.strictEqual(NM.greeting("דנה"), "ברוך הבא, דנה");
  NM.FEMALE.add("דנה");
  assert.strictEqual(NM.greeting("דנה"), "ברוכה הבאה, דנה");
  NM.FEMALE.delete("דנה");
  assert.strictEqual(NM.greeting(""), "");
});
test("roleName: who is signed in, as the current site names the roles; no list: as before", () => {
  assert.strictEqual(NM.roleName(ME.manager), "מנהל קורס");
  assert.strictEqual(NM.roleName(ME.viewer), "צופה");
  assert.strictEqual(NM.roleName(ME.grader), "בודק תרגילים");
  assert.strictEqual(NM.roleName(null), "בודק/ת תרגילים");
});
test("hello: signed in, a neutral welcome with the first name (the current site has no gendered one); no list: as before", () => {
  assert.strictEqual(NM.hello({ name: "בודקת לדוגמה", role: "editor" }, "מתן"), "שלום, בודקת");
  assert.strictEqual(NM.hello({ name: "  ", email: "a@example.com" }, "מתן"), "שלום");
  assert.strictEqual(NM.hello(null, "מתן"), NM.greeting("מתן"));
  assert.strictEqual(NM.hello(null, ""), "");
});

await run();
