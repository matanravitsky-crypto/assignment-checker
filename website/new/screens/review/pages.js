// The page images of a work, as the student gets it and as it was handed in, and the ones of the next works, loaded ahead.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { quietRender, render } from "../../core/router.js";
import { S } from "../../core/state.js";
import { pagesFrom, pagesQ, workKey } from "../../parts/works.js";

// the pages of a work (GET api/pages), once per work: null while it loads
export function pagesFor(A, id) {
  const key = workKey(A.id, id), known = S.pages[key];
  if (known !== undefined) return known;
  S.pages[key] = null;
  NA.pages(pagesQ(A, id)).then(
    (r) => { S.pages[key] = pagesFrom(r); },
    (e) => { S.pages[key] = { n: 0, sizes: [], v: "", error: NA.describeError(e) }; },
  ).then(() => { if (S.work && workKey(S.work.aid, S.work.id) === key) render(); });
  return null;
}
// The same work as the student gets it (GET api/new/marked). Read again when the work changed (a save draws the file anew);
// until the answer comes the pages known so far stay. {info, error}: info null while the first answer is on its way
const sigOf = (s) => `${NM.subSig(s)}|${(s.gradedWith && s.gradedWith.at) || ""}`;
export function markedFor(A, s) {
  const key = workKey(A.id, s.id), sig = sigOf(s), had = S.marked[key];
  if (had && had.sig === sig) return had;
  const now = S.marked[key] = { sig, info: had ? had.info : null, error: "", loading: true };
  NA.marked(pagesQ(A, s.id)).then((r) => { now.info = NM.markedFrom(r); }, (e) => { now.info = null; now.error = NA.describeError(e); })
    .then(() => { now.loading = false; if (S.marked[key] === now && S.work && workKey(S.work.aid, S.work.id) === key) render(); });
  return now;
}
// the state was read again, so something in the folder changed: maybe the file of the open work (OneDrive brings a file
// and its notes apart, when it was saved on another computer)
function againMarked() {
  const W = S.work, key = W && workKey(W.aid, W.id), had = key && S.marked[key], A = W && S.state && S.state.assignments.find((a) => a.id === W.aid);
  if (!had || had.loading || W.busy || !had.info || !A) return;
  NA.marked(pagesQ(A, W.id)).then((r) => {
    if (S.marked[key] !== had || JSON.stringify(NM.markedFrom(r)) === JSON.stringify(had.info)) return;
    had.info = NM.markedFrom(r);
    if (S.work === W) quietRender();
  }, () => {});
}
export const hooks = { loaded: () => againMarked() };

// the next works' pages load in the background, one by one, so moving on doesn't wait (website/app.js warmAround)
async function warmMarked(A, id, live) {
  const key = workKey(A.id, id), s = (A.subs || []).find((x) => x.id === id);
  if (!s) return true;
  if (!S.marked[key]) {
    try { S.marked[key] = { sig: sigOf(s), info: NM.markedFrom(await NA.marked({ ...pagesQ(A, id), ahead: true })), error: "", loading: false }; } catch { return false; }
    if (S.work && workKey(S.work.aid, S.work.id) === key) render();
  }
  const { info } = S.marked[key];
  if (!info || !info.n) return false;                       // no marked file: the pages as they were handed in
  await loadImages(key, info.n, live, (p) => NA.markedUrl({ ...pagesQ(A, id), page: p, v: info.v }));
  return true;
}
async function loadImages(key, n, live, url) {
  const imgs = warmed.get(key) || [];
  warmed.delete(key); warmed.set(key, imgs);
  while (warmed.size > WARM_KEEP) warmed.delete(warmed.keys().next().value);
  for (let p = imgs.length + 1; p <= n && live(); p++) {
    await new Promise((res) => { const im = new Image(); im.onload = im.onerror = res; im.src = url(p); imgs.push(im); });
  }
}
const WARM_AHEAD = 3, WARM_BEHIND = 1, WARM_KEEP = 10, WARM_WAIT_MS = 700;
const warmed = new Map();
let warmRun = 0;
export function warmAround(A, list, at) {
  const mine = ++warmRun;
  const targets = [...list.slice(at + 1, at + 1 + WARM_AHEAD), ...list.slice(Math.max(0, at - WARM_BEHIND), at).reverse()];
  const live = () => mine === warmRun && S.work && S.work.aid === A.id && !S.error;
  (async () => {
    await new Promise((res) => setTimeout(res, WARM_WAIT_MS));
    for (const id of targets) {
      if (!live()) return;
      const key = workKey(A.id, id);
      if (S.wkShow === "student" && await warmMarked(A, id, live)) continue;
      if (!live()) return;
      if (S.pages[key] === undefined) {
        S.pages[key] = null;
        try { S.pages[key] = pagesFrom(await NA.pages({ ...pagesQ(A, id), ahead: true })); } catch { delete S.pages[key]; continue; }
        if (S.work && workKey(S.work.aid, S.work.id) === key) render();
      }
      const pg = S.pages[key];
      if (!pg || !pg.v) continue;
      await loadImages(key, pg.n, live, (p) => NA.pageUrl({ ...pagesQ(A, id), page: p, v: pg.v }));
    }
  })();
}
