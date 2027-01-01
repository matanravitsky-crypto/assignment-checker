// "סנכרון" in the top bar.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { lgBox, lgBtn } from "../core/help.js";
import { $, esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { sawChanges } from "../core/loading.js";
import { pickDefaults } from "../core/place.js";
import { each } from "../core/registry.js";
import { render } from "../core/router.js";
import { S } from "../core/state.js";
import { loadIntegrity } from "../parts/integrity.js";

function renderSync() {
  const b = $("#sync-btn"), box = $("#sync-box"), x = S.sync.box || NM.offlineBox(S.oneDrive);
  b.disabled = S.sync.busy;
  b.classList.toggle("busy", S.sync.busy);
  $("span", b).textContent = S.sync.busy ? "מסנכרן…" : "סנכרון";
  box.hidden = !x;
  box.innerHTML = !x ? "" : `<div class="sync-box ${x.warn ? "warn" : ""}" role="status"><div class="sb-head">${x.warn ? ICON.warn : ICON.check}<b>${esc(x.title)}</b>${lgBtn("sync")}
      ${S.sync.box ? `<button type="button" class="btn ghost small" data-act="sync-close" aria-label="סגור">${ICON.close}</button>` : ""}</div>
    ${lgBox("sync")}<ul>${x.lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></div>`;
}

// an old system answers 404 (website/app.js OLD_SYSTEM): it is told so, in a line
const OLD_SYSTEM = "המערכת שרצה במחשב הזה מלפני כפתור הסנכרון והיא לא מתעדכנת לבד. היא מתעדכנת מ-GitHub כשהיא עולה, אז מפעילים מחדש את המחשב ואז הכפתור יעבוד.";
async function syncGo() {
  if (S.sync.busy) return;
  S.sync.busy = true; render();
  const held = S.state;
  try {
    const rep = await NA.refresh();
    S.state = NA.mergeState(S.state, rep.state);
    if (rep.state && rep.state.me) S.me = rep.state.me;
    each("gone");
    pickDefaults();
    sawChanges(rep.sig);
    const lines = NM.syncLines(held, S.state, rep), changed = lines.length - 1;
    S.sync.box = { warn: NM.syncWarn(rep), lines,
      title: NM.syncTitle(changed, rep) };
    if (rep.onedrive && rep.onedrive.connected !== undefined) S.oneDrive = rep.onedrive.connected;
    loadIntegrity();
  } catch (e) {
    const old = e.status === 404;
    S.sync.box = { warn: true, title: old ? "המערכת במחשב הזה ישנה" : "הסנכרון לא הצליח", lines: [old ? OLD_SYSTEM : NA.describeError(e)] };
  }
  S.sync.busy = false;
  render();
}

export const hooks = {
  frame: () => renderSync(),
  acts: {
    "sync-go": () => syncGo(),
    "sync-close"() { S.sync.box = null; render(); },
  },
};
