// The page images of a work, and the ones of the next works, loaded ahead.
import { NA } from "../../api.js";
import { render } from "../../core/router.js";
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
// the next works' pages load in the background, one by one, so moving on doesn't wait (website/app.js warmAround)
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
      if (S.pages[key] === undefined) {
        S.pages[key] = null;
        try { S.pages[key] = pagesFrom(await NA.pages({ ...pagesQ(A, id), ahead: true })); } catch { delete S.pages[key]; continue; }
        if (S.work && workKey(S.work.aid, S.work.id) === key) render();
      }
      const pg = S.pages[key];
      if (!pg || !pg.v) continue;
      const imgs = warmed.get(key) || [];
      warmed.delete(key); warmed.set(key, imgs);
      while (warmed.size > WARM_KEEP) warmed.delete(warmed.keys().next().value);
      for (let p = imgs.length + 1; p <= pg.n; p++) {
        if (!live()) return;
        await new Promise((res) => { const im = new Image(); im.onload = im.onerror = res; im.src = NA.pageUrl({ ...pagesQ(A, id), page: p, v: pg.v }); imgs.push(im); });
      }
    }
  })();
}
