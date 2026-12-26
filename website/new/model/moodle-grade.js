// The grade that goes to Moodle by the course settings, as moodle/course_settings.py works it out, and the examples of the page.

// what moodle/course_settings.py reads as a number (_num: not a bool, finite), and what save takes (0 to 100)
export const isNum = (v) => typeof v === "number" && Number.isFinite(v);
export const inRange = (v) => isNum(v) && v >= 0 && v <= 100;
export const validRow = (r) => !!r && typeof r === "object" && isNum(r.from) && isNum(r.to);

// same rule as moodle/course_settings.moodle_grade, bad values too: "fixed" without a number and an unknown mode are
// "grade"; a table row that is not a dict with a numeric from and to is skipped; of the rows with the largest "from"
// not above the grade, the larger "to" (the server sorts by (from, to) and takes the last). `max` is unused
export function moodleGrade(settings, grade, max) { // eslint-disable-line no-unused-vars
  const m = settings && typeof settings === "object" && settings.moodle && typeof settings.moodle === "object" ? settings.moodle : {};
  const g = Number(grade);
  if (m.mode === "share" || m.mode === "none") return null;
  if (m.mode === "fixed" && isNum(m.fixed)) return g > 0 ? m.fixed : 0;
  if (m.mode === "table" && Array.isArray(m.table)) {
    let best = null;
    for (const r of m.table) {
      if (validRow(r) && r.from <= g && (!best || r.from > best.from || (r.from === best.from && r.to > best.to))) best = r;
    }
    if (best) return best.to;
  }
  return g;
}

// The table as Moodle gets it: each row from its grade until the next row's ("until" null: and up), the same grade
// twice is the larger "to"; `under`: grades below the first row go as they are (null: the first row starts at 0)
export function tableRanges(table) {
  const rows = (Array.isArray(table) ? table : []).filter(validRow).slice().sort((p, q) => p.from - q.from || p.to - q.to);
  const one = [];
  rows.forEach((r) => { if (one.length && one[one.length - 1].from === r.from) one[one.length - 1] = r; else one.push(r); });
  return { under: one.length && one[0].from > 0 ? one[0].from : null,
    rows: one.map((r, i) => ({ from: r.from, until: i + 1 < one.length ? one[i + 1].from : null, to: r.to })) };
}

// a grade as the grades files write a converted one (grades._written, f"{x:g}": six significant digits, no ".0")
export const gNum = (x) => (isNum(x) ? Number(x.toPrecision(6)) : x);

// a few grades and what Moodle gets for each (moodleGrade, as written); null under share: there the grade is by what
// was handed in
export const MOODLE_SAMPLES = [100, 85, 60, 30, 0];
export const moodleSamples = (s) => (moodleGrade(s, 0) === null ? null : MOODLE_SAMPLES.map((grade) => ({ grade, moodle: gNum(moodleGrade(s, grade)) })));

// a grade typed into the preview ("נסו ציון") and what Moodle gets for it, or null when nothing goes up: grades.to_moodle
// converts only a grade Moodle would take (schema.valid_grade: a number from 0 to the assignment's max), and a
// converted grade above the max is held back too; null under share as well (there it is by what was handed in)
export function moodleTry(s, raw, max = 100) {
  const t = String(raw ?? "").trim(), g = t === "" ? NaN : Number(t);
  if (!Number.isFinite(g) || g < 0 || g > max) return null;
  const got = moodleGrade(s, g);
  return isNum(got) && got >= 0 && got <= max ? gNum(got) : null;
}

// The names of the course's assignments that keep a Moodle policy of their own, from `ownPolicy` in GET
// api/new/course-settings (dashboard/new_api._own_policy: a truthy moodle_grade in Assignment details.json, which
// grades.to_moodle leaves out of the course's setting): "הגשה N" by its slot, else its title up to " - ", else its
// folder. null when the answer has no list (an older server): the page then says nothing rather than guess
export function ownMoodlePolicy(list) {
  if (!Array.isArray(list)) return null;
  return list.filter((x) => x && typeof x === "object").map((x) => (Number.isInteger(x.slot) && x.slot >= 0 ? `הגשה ${x.slot}`
    : String(x.title || "").split(" - ")[0].trim() || String(x.folder || "")));
}
