// Reading the state of the shared folder: the first load, the sign-in before it, and the poll that notices a change.
import { NA } from "../api.js";
import { each, first } from "./registry.js";
import { render } from "./router.js";
import { pickDefaults, S } from "./state.js";
import { toast } from "./toast.js";

let loadP = null, meGen = 0;                                // the load in flight; meGen: a name saved here since a load began makes that load's `me` old
let lastSig = null, lastVersion = null, touchedAt = 0;      // what the page shows now: the state's signature, the system's version; when a field was last touched
let pollP = null, changesFailed = 0, reloading = false;     // the round of the poll in flight, how many rounds in a row did not answer, a reload on its way

// a name was saved: a load that began before it must not bring the old one back
export const meSaved = () => { meGen++; };
// the state with this signature is on the page already ("סנכרון" brought it)
export const sawChanges = (sig) => { if (sig) lastSig = sig; };

// one load at a time: a second call while one runs gets that one (settle() waits for it). Never throws.
export function load() {
  if (loadP) return loadP;
  const gen = meGen;
  loadP = (async () => {
    try {
      await signIn();
      const next = await NA.state(NA.haveOf(S.state));
      S.state = NA.mergeState(S.state, next);
      each("gone");
      if (gen === meGen) S.me = next.me || S.me;  // a name saved while this load ran stays (loadFresh brings it)
      S.error = null;
      changesFailed = 0;
      pickDefaults();
      each("loaded", next);
    } catch (e) {
      S.error = e;
    } finally {
      loadP = null;
      S.loading = false;
      render();
    }
  })();
  return loadP;
}

// something typed and not saved, that reloading the page would lose: each screen says so of its own
export const dirtyDrafts = () => !!first("unsaved");
// one api/changes call at a time (website/app.js changesBusy): the interval, the page coming back into view and a save
// (which waits for this one first) all ask
export function poll() {
  if (pollP || reloading || document.hidden || loadP || editing() || first("saving")) return pollP;
  if (S.error || S.loading) { load(); return null; }
  pollP = pollRound().finally(() => { pollP = null; });
  return pollP;
}
export const startPolling = () => setInterval(poll, POLL_MS);

const POLL_MS = 5000;        // like CHANGES_POLL_MS in website/app.js
const FIELD_IDLE_MS = 15000; // a focused field holds the reload only this long after it was last touched
const settle = async () => { while (loadP) await loadP; };
// a load that begins after now: one already running may have read the folder before what this page just changed
export const loadFresh = async () => { await settle(); return load(); };
// api/changes, in order: an answer older than one already taken (the calls overlapped) is dropped, as null
let changesSeq = 0, changesTaken = 0;
async function askChanges() {
  const seq = ++changesSeq, c = await NA.changes();
  if (seq < changesTaken) return null;
  changesTaken = seq;
  return c;
}

// The work right now, as the system has it: this page may show an older one (the state reloads every few seconds).
// A change made on another work (regraded, saved somewhere else) is refused here, and the server refuses a mark that
// moved since (`was`, website/app.js movedMarks). Returns true when saved.
// the state as the system has it now: a round of the poll that began before this save first, then this save's own ask
export async function freshState() {
  await pollP;
  await settle();
  const c = await askChanges();
  if (!c || c.sig !== lastSig) { await loadFresh(); if (c) lastSig = c.sig; }
}
// Sign-in (website/auth.js), as website/app.js connect() does it: once the system answers, and before anything is
// loaded, a system with a permissions list (health.access) shows the sign-in screen over the page, and the load goes on
// only after someone signed in (BodekAuth.ensure). Asked once; a system that did not answer (NA.health throws: "no
// connection") or a sign-in that did not come back is asked again by the next load ("לנסות שוב", the poll)
let signedIn = false;
async function signIn() {
  const AUTH = window.BodekAuth;
  if (signedIn || !AUTH) return;
  const h = await NA.health();
  if (h && h.access && !(await AUTH.ensure(NA.BASE))) return;
  signedIn = true;
}
// every 5 s while the page is visible: NA.changes() gives {sig, version}; a new sig reloads the state, a new version the page
const editing = () => {
  const el = document.activeElement;
  return !!el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && Date.now() - touchedAt < FIELD_IDLE_MS;
};
async function pollRound() {
  try {
    const c = await askChanges();
    changesFailed = 0;
    if (!c) return;  // a newer answer was already taken
    // the system updated itself (dashboard/updater.py) and came back: the page too, never over what was not saved.
    // While a draft is open, lastVersion stays (the next round asks again once it is saved or dropped) and the state
    // still reloads below
    if (lastVersion !== null && c.version && c.version !== lastVersion) {
      if (!dirtyDrafts()) {
        reloading = true;
        toast("המערכת התעדכנה לגרסה חדשה. טוען מחדש…");
        setTimeout(() => location.reload(), 1500);
        return;
      }
    } else lastVersion = c.version || lastVersion;
    const changed = lastSig !== null && c.sig !== lastSig;
    lastSig = c.sig;
    if (changed) await load();
  } catch (e) {
    // one answer that did not come is not "no connection" (website/app.js tries again next round); two in a row are
    if (++changesFailed >= 2) { S.error = e; render(); }
  }
}
export const touched = (e) => { if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) touchedAt = Date.now(); };
