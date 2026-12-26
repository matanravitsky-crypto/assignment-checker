// website/new/model/ready.js. Run: node tests/new_ui/model/ready_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("readyStep: install, then sign-in, then ready; a running one is busy", () => {
  const s = (d) => NM.readyStep(d).step;
  assert.strictEqual(s(null), "unknown");
  assert.strictEqual(s({ installed: false, installing: true }), "installing");
  assert.strictEqual(s({ installed: false }), "install");
  assert.strictEqual(s({ installed: true, logged_in: false, login_running: true }), "logging");
  assert.strictEqual(s({ installed: true, logged_in: false }), "login");
  assert.strictEqual(s({ installed: true, logged_in: true }), "ok");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false, login_running: true }).busy, true);
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: true }).busy, false);
  assert.ok(NM.readyStep({ installed: false }).text.includes("Claude Code"));
  assert.strictEqual(NM.readyStep({ installed: false, installing: true }).busy, true);
  assert.strictEqual(NM.readyStep({ installed: false }).busy, false);
  assert.strictEqual(NM.readyStep({ installed: false }).text, "Claude Code לא מותקן במחשב הזה.");
  assert.strictEqual(NM.readyStep({ installed: false, installing: true }).text, "מתקין את Claude Code… (כדקה)");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false }).text, "Claude Code מותקן, אבל לא מחובר לחשבון שלך.");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false, login_running: true }).text, "נפתח דף התחברות בדפדפן. אחרי ההתחברות זה יתעדכן לבד.");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: true }).text, "Claude Code מחובר. אפשר לבדוק עבודות מהמחשב הזה.");
  assert.strictEqual(NM.READY_POLL_MS, 3000);
  assert.strictEqual(NM.READY_GIVE_UP_MS, 600000);
});

await run();
