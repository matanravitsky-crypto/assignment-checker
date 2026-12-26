// The questions of a rubric and their labels: finding the question a mark is on.

export const deductOf = (m) => Number(m && m.deduct) || 0;
// a mark's part is its question's label; spaces don't count (the current site's normLabel)
export const normLabel = (t) => String(t ?? "").replace(/\s+/g, "");
// the sections' names in a narrow place: "8א" for "דף וקטורים 8א" when every one of them is of the same sheet; else as they are
export function shortLabels(labels) {
  const m = (labels || []).map((l) => /^(.*\S)\s+(\d+\s*[א-ת]?)$/.exec(String(l)));
  return m.length && m.every((x) => x && x[1] === m[0][1]) ? m.map((x) => x[2]) : [...(labels || [])];
}
export const questionOf = (a, part) => {
  const want = normLabel(part);
  return want ? ((a && a.rubric) || []).findIndex((q) => normLabel(q.label) === want) : -1;
};
