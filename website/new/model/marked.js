// A work as the student gets it (GET api/new/marked): where the boxes and the notes stand on the pages of the marked PDF,
// and moving them. A mark's box is in thousandths of the student's own page; a marked page may be wider, with a margin for
// the notes on its right, and `share` is the part of its width that is the student's page. No DOM here.
const round = (v) => Math.round(v * 10) / 10;
const lim = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

// the answer as the screen keeps it; n: how many pages (0: this work has no marked file)
export function markedFrom(r) {
  const sizes = (r && r.sizes) || [];
  return { n: sizes.length, sizes, v: (r && r.v) || "", first: Number(r && r.first) || 0, shares: (r && r.shares) || [],
    spots: (r && r.spots) || {}, drawn: (r && r.drawn) || {}, places: (r && r.places) || [], boxes: !!(r && r.boxes), moves: !!(r && r.moves) };
}
// the student's page that marked page p (from 1) shows: 0 for the grade page
export const workPage = (info, p) => Math.max(0, p - info.first);
export const shareOf = (info, page) => Number(info.shares[info.first + page - 1]) || 1;

// a box of the student's page on the marked page, and back. Boxes are {x0, y0, x1, y1}, thousandths
export const toMarked = (b, share) => ({ x0: b.x0 * share, y0: Number(b.y0), x1: b.x1 * share, y1: Number(b.y1) });
export const fromMarked = (b, share) => ({ x0: round(b.x0 / share), y0: round(b.y0), x1: round(b.x1 / share), y1: round(b.y1) });
const rect = (a) => ({ x0: Number(a[0]), y0: Number(a[1]), x1: Number(a[2]), y1: Number(a[3]) });
export const asList = (b) => [b.x0, b.y0, b.x1, b.y1];

// where the note of mark i stands on its marked page: where it was moved here (edit), else where the system drew it; null
// when it is on no page (its words are on the grade page) or the file does not say
export function noteSpot(info, i, page, edit) {
  if (edit && edit.at && edit.at.length === 4) return toMarked(rect(edit.at), shareOf(info, page));
  const at = info.spots[i];
  return Array.isArray(at) && at.length === 4 ? rect(at) : null;
}

// where the box of mark i stands on its marked page: as it was changed here, else as it was drawn (m: the mark, or a note of my own)
export function markBox(info, i, m, page, edit) {
  const at = !(edit && edit.box) && info.drawn[i];
  return toMarked(Array.isArray(at) && at.length === 4 ? rect(at) : m, shareOf(info, page));
}

// moved by (dx, dy) and kept inside the page: a move never changes the size. right: how far right it may go
export function moveBox(b, dx, dy, right = 1000) {
  const w = b.x1 - b.x0, h = b.y1 - b.y0, x0 = round(lim(b.x0 + dx, 0, Math.max(0, right - w))), y0 = round(lim(b.y0 + dy, 0, Math.max(0, 1000 - h)));
  return { x0, y0, x1: x0 + w, y1: y0 + h };
}
// its bottom right corner moved by (dx, dy); never smaller than a word
const MIN_W = 25, MIN_H = 18;
export function sizeBox(b, dx, dy, right = 1000) {
  return { x0: b.x0, y0: b.y0, x1: round(lim(b.x1 + dx, Math.min(right, b.x0 + MIN_W), right)), y1: round(lim(b.y1 + dy, Math.min(1000, b.y0 + MIN_H), 1000)) };
}
// the part of a page's picture that a box shows, as a background: a note being moved looks as it does on the page
export function cropOf(b) {
  const w = Math.max(1, b.x1 - b.x0), h = Math.max(1, b.y1 - b.y0), at = (from, size) => (size >= 1000 ? 0 : (100 * from) / (1000 - size));
  return { size: `${round(100000 / w)}% ${round(100000 / h)}%`, position: `${round(at(b.x0, w))}% ${round(at(b.y0, h))}%` };
}
