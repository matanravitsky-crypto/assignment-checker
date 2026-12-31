// website/new/model/connection.js. Run: node tests/new_ui/model/connection_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { WAIT_MS } from "../../../website/new/model/connection.js";
import { run, test } from "../page.mjs";

const at = (o) => NM.stillWaiting({ status: 0, open: true, known: true, since: 1000, now: 2000, ...o });

test("a restart of a few seconds is waited for, on an open page and on one that opens now", () => {
  assert.ok(at({}));
  assert.ok(at({ open: false }));
  assert.ok(at({ known: false }));
});
test("a computer that never was connected gets the instructions at once", () => {
  assert.ok(!at({ open: false, known: false }));
});
test("the wait ends, and an answer that is an error is not waited for", () => {
  assert.ok(at({ now: 1000 + WAIT_MS - 1 }));
  assert.ok(!at({ now: 1000 + WAIT_MS }));
  assert.ok(!at({ status: 503 }));
  assert.ok(!at({ status: undefined }));
});
await run();
