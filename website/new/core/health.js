// What the system on this computer can do (GET api/health): S.health.
import { NA } from "../api.js";
import { render } from "./router.js";
import { S } from "./state.js";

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

export const hooks = {
  loaded: () => { healthOf(); },
  acts: { "health-retry"() { S.healthErr = null; render(); } },
};
