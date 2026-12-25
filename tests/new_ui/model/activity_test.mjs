// website/new/model/activity.js. Run: node tests/new_ui/model/activity_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("activity: newest first, at most the limit, every entry has an actor", () => {
  const a = { log: [{ at: "2026-12-01T10:00", kind: "pull", text: "p" }, { at: "2026-12-02T09:00", kind: "grade", text: "g", actor: "מתן" }, { at: "2026-11-30T09:00", kind: "return", text: "r" }] };
  assert.deepStrictEqual(NM.activity({ log: a.log.slice(0, 2) }, 1).map((x) => x.at), ["2026-12-02T09:00"]);
  assert.deepStrictEqual(NM.activity(a).map((x) => x.at), ["2026-12-02T09:00", "2026-12-01T10:00", "2026-11-30T09:00"]);
  assert.deepStrictEqual(NM.activity(a, 10)[1], { at: "2026-12-01T10:00", kind: "pull", text: "p", actor: "" });
  assert.deepStrictEqual(NM.activity({}, 5), []);
  assert.strictEqual(a.log[0].at, "2026-12-01T10:00");   // the state's own list is not reordered
});

await run();
