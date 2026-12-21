// The new interface's logic: pure functions over the JSON of GET /api/state (no DOM, no network).
// app.js renders with it and api.js talks to the server; tests/new_ui/model_test.js runs it in Node.
(function (root) {
  const GRADED = ["graded", "returned"];
  const isGraded = (s) => GRADED.includes(s.status);
  const subsOf = (a) => (a && Array.isArray(a.subs) ? a.subs : []);
  const hasKind = (s) => typeof s.reviewKind === "string" && s.reviewKind !== "";
  const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d;

  const coursesOf = (state) => (state.courses || []).map((c) => ({
    id: c.id, name: c.name, assignments: (state.assignments || []).filter((a) => a.courseId === c.id),
  }));

  const countsOf = (a) => {
    const subs = subsOf(a);
    return {
      pulled: subs.length,
      graded: subs.filter(isGraded).length,
      review: subs.filter(hasKind).length,
      approved: subs.filter((s) => s.approved).length,
      returned: subs.filter((s) => s.status === "returned").length,
    };
  };

  // each stage: "done" | "now" | "wait"
  const stageOf = (a) => {
    if (!a || a.empty) return { pull: "now", rubric: "wait", grade: "wait", review: "wait" };
    const c = countsOf(a);
    const pull = c.pulled > 0 ? "done" : "now";
    // noRubric is a reason string, "" when the rubric (or the official key) gives the points; it can exist before any pull
    const rubric = a.noRubric ? "now" : "done";
    const grade = c.pulled === 0 || (rubric !== "done" && c.graded === 0) ? "wait" : c.graded === c.pulled ? "done" : "now";
    // works that need a person count even when they were never graded (failed, unreadable)
    const review = c.review > 0 || c.graded > c.returned ? "now" : c.graded > 0 ? "done" : "wait";
    return { pull, rubric, grade, review };
  };

  const gradesOf = (a) => subsOf(a).filter(isGraded).map((s) => s.score)
    .filter((x) => x !== null && x !== undefined && x !== "" && Number.isFinite(Number(x))).map(Number);
  const mean = (xs) => (xs.length ? round(xs.reduce((p, q) => p + q, 0) / xs.length, 1) : null);
  const median = (xs) => {
    if (!xs.length) return null;
    const s = [...xs].sort((p, q) => p - q), m = s.length >> 1;
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };

  const FILTERS = ["all", "todo", "seen", "person", "edited", "sel"];
  function filterWorks(subs, { filter, query, seen, sel }) {
    seen = seen || new Set(); sel = sel || new Set();
    const q = String(query || "").trim();
    const test = {
      all: () => true,
      todo: (s) => isGraded(s) && !seen.has(s.id),
      seen: (s) => seen.has(s.id),
      person: hasKind,
      edited: (s) => !!s.approved,
      sel: (s) => sel.has(s.id),
    }[filter] || (() => true);
    return subs.filter(test).filter((s) => !q || String(s.id).includes(q));
  }

  // new points per question after the editor's changes; edits: {i, deduct} | {i, remove:true} | {add:true, part, deduct}
  function pointsAfterEdits(a, sub, edits) {
    const rubric = (a && a.rubric) || [];
    const pts = rubric.map((_, i) => Number((sub.q || [])[i]) || 0);
    const marks = sub.marks || [];
    const qOf = (part) => rubric.findIndex((q) => q.label === part);
    const move = (qi, by) => {
      if (qi < 0) return;
      pts[qi] = Math.min(rubric[qi].points, Math.max(0, pts[qi] + by));
    };
    for (const e of edits || []) {
      if (e.add) { move(qOf(e.part), -(Number(e.deduct) || 0)); continue; }
      const m = marks[e.i];
      if (!m) continue;
      const old = Number(m.deduct) || 0;
      move(qOf(m.part), old - (e.remove ? 0 : Number(e.deduct) || 0));
    }
    return pts.map((x) => round(x, 2));
  }

  function uploadNumbers(subs, scope, seen, sel) {
    seen = seen || new Set(); sel = sel || new Set();
    return subs.filter((s) => s.status === "graded")
      .filter((s) => scope === "all" || (scope === "seen" && seen.has(s.id)) || (scope === "sel" && sel.has(s.id)))
      .map((s) => s.id);
  }

  const FEMALE = new Set();
  const greeting = (name) => (!name ? "" : `${FEMALE.has(name) ? "ברוכה הבאה" : "ברוך הבא"}, ${name}`);

  // the free text of the course settings: every line a rule, a line with ? or "לא בטוח" a question (the prototype's understand())
  function freeLines(text) {
    return String(text || "").split("\n").map((l) => l.replace(/^\s*([-•*]|\d+[.)])\s*/, "").trim()).filter(Boolean).map((l) => {
      const m = l.match(/בהגש(?:ה|ות)\s+([0-9][0-9 ,ו-]*)/);
      return { text: l, kind: /\?\s*$|לא בטוח/.test(l) ? "question" : "rule", scope: m ? (/^\d+$/.test(m[1].trim()) ? `רק הגשה ${m[1].trim()}` : `רק הגשות ${m[1].trim().replace(/ ו-?/g, " ו-")}`) : "כל ההגשות" };
    });
  }

  // same rule as moodle/course_settings.moodle_grade; `max` is kept for the signature and unused by the step rule
  function moodleGrade(settings, grade, max) { // eslint-disable-line no-unused-vars
    const m = (settings && settings.moodle) || { mode: "grade" };
    const g = Number(grade);
    if (m.mode === "fixed") return g > 0 ? Number(m.fixed) : 0;
    if (m.mode === "share") return null;
    if (m.mode === "table") {
      let best = null;
      for (const r of m.table || []) {
        const from = Number(r.from);
        if (from <= g && (best === null || from > Number(best.from))) best = r;
      }
      return best ? Number(best.to) : g;
    }
    return g;
  }

  const NM = { coursesOf, countsOf, stageOf, gradesOf, mean, median, FILTERS, filterWorks, pointsAfterEdits,
    uploadNumbers, FEMALE, greeting, freeLines, moodleGrade };
  if (typeof module === "object") module.exports = NM; else root.NM = NM;
})(this);
