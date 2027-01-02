// Reading the state of the shared folder: the first load, the sign-in before it, and the
// poll that notices a change.
import { NA } from "../api.js";
import * as NM from "../model/index.js";
import { pickDefaults } from "./place.js";
import { each, first } from "./registry.js";
import { render } from "./router.js";
import { S } from "./state.js";
import { store } from "./store.js";
import { stay, toast } from "./toast.js";

const POLL_MS = 5000;        // like CHANGES_POLL_MS in website/app.js
const FIELD_IDLE_MS = 15000; // a focused field holds the reload only this long after it was last touched
const AGAIN_MS = 1500;       // a system that does not answer is asked again this soon

let loadP = null, meGen = 0;                                // the load in flight; meGen: a name saved here since a load began makes that load's `me` old
let lastSig = null, lastVersion = null, touchedAt = 0;      // what the page shows now: the state's signature, the system's version; when a field was last touched
let pollP = null, changesFailed = 0, reloading = false;     // the round of the poll in flight, how many rounds in a row did not answer, a reload on its way

// A system that does not answer is waited for (NM.stillWaiting): an open page stays as it is, with a line at the bottom,
// and one that opens now goes on connecting. Only then "אין חיבור". true = still waiting, and it is asked again soon
const openedAt = Date.now();
let awaySince = 0, againT = null, owed = false;             // since when an open page has no answer; a load it still has to do
function waitFor(e) {
  const now = Date.now(), open = !!S.state;
  if (open && !awaySince) awaySince = now;
  if (!NM.stillWaiting({ status: e.status, open, known: store.get("connected", false), since: open ? awaySince : openedAt, now })) return false;
  clearTimeout(againT);
  againT = setTimeout(poll, AGAIN_MS);
  return true;
}
function answered() {
  awaySince = changesFailed = 0;
  stay("");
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

// one load at a time: a second call while one runs gets that one (settle() waits for it). Never throws.
export function load() {
  if (loadP) return loadP;
  const gen = meGen;
  loadP = (async () => {
    let waiting = false;
    try {
      await signIn();
      if (S.loading) { S.reading = true; render(); }        // connected: from here on the wait is for the folder (gate.js)
      const next = await NA.state(NA.haveOf(S.state));
      S.state = NA.mergeState(S.state, next);
      each("gone");
      if (gen === meGen) S.me = next.me || S.me;  // a name saved while this load ran stays (loadFresh brings it)
      S.error = null;
      owed = false;
      answered();
      store.set("connected", true);
      pickDefaults();
      each("loaded", next);
    } catch (e) {
      waiting = waitFor(e);
      owed = waiting && !!S.state;
      if (!waiting) { stay(""); S.error = e; }
    } finally {
      loadP = null;
      S.waiting = waiting && !S.state;
      S.loading = S.waiting;
      S.reading = false;
      render();
    }
  })();
  return loadP;
}
const settle = async () => { while (loadP) await loadP; };
// a load that begins after now: one already running may have read the folder before what this page just changed
export const loadFresh = async () => { await settle(); return load(); };
// a name was saved: a load that began before it must not bring the old one back
export const meSaved = () => { meGen++; };

// api/changes, in order: an answer older than one already taken (the calls overlapped) is dropped, as null
let changesSeq = 0, changesTaken = 0;
async function askChanges() {
  const seq = ++changesSeq, c = await NA.changes();
  if (seq < changesTaken) return null;
  changesTaken = seq;
  return c;
}
// the state as the system has it now: a round of the poll that began before this save first, then this save's own ask
export async function freshState() {
  await pollP;
  await settle();
  const c = await askChanges();
  if (!c || c.sig !== lastSig) { await loadFresh(); if (c) lastSig = c.sig; }
}
// the state with this signature is on the page already ("סנכרון" brought it)
export const sawChanges = (sig) => { if (sig) lastSig = sig; };

// something typed and not saved, that reloading the page would lose: each screen says so of its own
export const dirtyDrafts = () => !!first("unsaved");
// a field someone is typing in now: the reload waits, or it would take the text from under their hands
export const touched = (e) => { if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) touchedAt = Date.now(); };
const editing = () => {
  const el = document.activeElement;
  return !!el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && Date.now() - touchedAt < FIELD_IDLE_MS;
};

// the poll, every POLL_MS while the page is visible: NA.changes() gives {sig, version}; a new sig reloads the state, a new
// version the page
async function pollRound() {
  try {
    const c = await askChanges();
    answered();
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
    const link = c.oneDriveConnected === undefined ? null : c.oneDriveConnected;  // an older system does not say
    if (link !== S.oneDrive) { S.oneDrive = link; render(); }
    const changed = lastSig !== null && c.sig !== lastSig;
    lastSig = c.sig;
    if (changed || owed) await load();
  } catch (e) {
    // one answer that did not come is nothing (website/app.js tries again next round); two in a row are said on the page,
    // which stays as it is, and only a system that does not come back is "no connection"
    const waiting = waitFor(e);
    if (++changesFailed < 2) return;
    if (waiting) stay("אין תשובה מהמערכת. מתחבר שוב…");
    else { stay(""); S.error = e; render(); }
  }
}
// one api/changes call at a time (website/app.js changesBusy): the interval, the page coming back into view and a save
// (which waits for this one first) all ask
export function poll() {
  if (pollP || reloading || document.hidden || loadP || editing() || first("saving")) return pollP;
  if (S.error || S.loading) { load(); return null; }
  pollP = pollRound().finally(() => { pollP = null; });
  return pollP;
}
export const startPolling = () => setInterval(poll, POLL_MS);
