// What the system on this computer can do (GET api/health): S.health.
import { NA } from "../api.js";
import { render } from "./router.js";
import { ICON } from "./icons.js";
import { S } from "./state.js";
import { toast } from "./toast.js";

// GET api/health, once (and again from "לנסות שוב"): pullByScript / uploadByScript say the system here pulls and
// uploads by a pasted script. null while it is asked
let healthP = null, healthTimer = null;
export function healthOf() {
  if (S.health || S.healthErr || healthP) return S.health;
  healthP = NA.health().then((h) => { S.health = h; S.healthErr = null; if (h.checking || !h.claude) followHealth(); }, (e) => { S.healthErr = e; })
    .finally(() => { healthP = null; render(); });
  return null;
}
// while the system still checks Claude Code (checking: true), it is asked again every 2.5 seconds, and "בדוק" waits
// for the answer only when it says no (website/app.js followHealth). After a "no" every 15 seconds: someone who signs
// in to Claude Code now can go on without loading the page again
function followHealth() {
  if (healthTimer) return;
  healthTimer = setTimeout(async () => {
    healthTimer = null;
    const h = await NA.health().catch(() => null);
    if (!h) return;
    const was = S.health, same = was && was.checking === h.checking && was.claudeVia === h.claudeVia;
    S.health = h;
    if (!same) render();
    if (h.checking || !h.claude) followHealth();
  }, S.health && S.health.checking ? 2500 : 15000);
}

// Signs in to Claude Code, or renews a sign-in that ends soon: the system opens Claude's page in the browser, the person
// presses Authorize there, and this asks every 3 seconds (up to 5 minutes) until it worked
const needsClaude = () => !S.health || !S.health.claude || !!S.health.claudeEnds;
async function renewClaude() {
  try {
    const r = await NA.claudeLogin(true);
    if (!r.started && !r.running) {  // e.g. Claude Code isn't installed: the grading page has the install
      toast(r.message, ICON.warn);
      if (!S.health || !S.health.claude) location.hash = "#grade";
      return;
    }
    toast("נפתח דף של Claude בדפדפן. נכנסים עם החשבון שיש בו מנוי ולוחצים Authorize");
    for (let i = 0; i < 100 && needsClaude(); i += 1) {
      await new Promise((ok) => setTimeout(ok, 3000));
      const h = await NA.health().catch(() => null);
      if (h) S.health = h;
    }
    if (!needsClaude()) toast("Claude מחובר");
    render();
  } catch (e) { toast(e.message, ICON.warn); }
}

export const hooks = {
  loaded: () => { healthOf(); },
  acts: {
    "claude-renew"(btn, e) { if (e && e.preventDefault) e.preventDefault(); renewClaude(); },
    "health-retry"() { S.healthErr = null; render(); } },
};
