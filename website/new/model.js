// The new interface's logic: pure functions over the JSON of GET /api/state (no DOM, no network).
// app.js renders with it and api.js talks to the server; tests/new_ui/model_test.js runs it in Node.
(function (root) {
  const GRADED = ["graded", "returned"];
  const isGraded = (s) => GRADED.includes(s.status);
  const subsOf = (a) => (a && Array.isArray(a.subs) ? a.subs : []);
  const kindSet = (s) => typeof s.reviewKind === "string" && s.reviewKind !== "";
  // waits for a person: a kind from the grading, and nobody saved it since (the current site's queue: !approved && review)
  const hasKind = (s) => kindSet(s) && !s.approved;
  const round = (x, d) => Math.round(x * 10 ** d) / 10 ** d;

  // a course's id is "<year>/<semester>/<course>" (paths.course_id, `folder` in /api/state); its NAME, the last part, is
  // what the permissions list holds, valid in every semester (paths.course_name: a plain name stays as it is)
  const courseName = (id) => String(id == null ? "" : id).replace(/\\/g, "/").replace(/\/+$/, "").split("/").pop();
  // the year and semester of a course: from /api/state, or from its id when the answer has none
  const periodOfCourse = (c) => {
    const parts = String((c && c.folder) || "").split("/");
    return { year: (c && c.year) || (parts.length === 3 ? parts[0] : null), semester: (c && c.semester) || (parts.length === 3 ? parts[1] : null) };
  };
  const coursesOf = (state) => (state.courses || []).map((c) => ({
    id: c.id, name: c.name, folder: c.folder, ...periodOfCourse(c),
    assignments: (state.assignments || []).filter((a) => a.courseId === c.id),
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

  // the points per question alone ("פרטי המטלה"), with no rubric behind them: no criteria, no deductions, no PDF, no key.
  // Grading takes them, so the server's noRubric is ""; the rubric stage is not done yet, unless works were graded so
  const POINTS_ONLY = "יש רק ניקוד לכל סעיף, עוד אין מחוון.";
  const pointsOnly = (a) => !!a && !a.noRubric && !a.officialKey && !(a.rubricFile && a.rubricFile.pdf) && (a.rubric || []).length > 0
    && a.rubric.every((q) => !q.criteria && !(q.deductions || []).length);

  // each stage: "done" | "now" | "wait"
  const stageOf = (a) => {
    if (!a || a.empty) return { pull: "now", rubric: "wait", grade: "wait", review: "wait" };
    const c = countsOf(a);
    const pull = c.pulled > 0 ? "done" : "now";
    // noRubric is a reason string, "" when the rubric (or the official key) gives the points; it can exist before any pull
    const rubric = a.noRubric || (pointsOnly(a) && !c.graded) ? "now" : "done";
    const grade = c.pulled === 0 || (rubric !== "done" && c.graded === 0) ? "wait" : c.graded === c.pulled ? "done" : "now";
    // works that need a person count even when they were never graded (failed, unreadable)
    const review = c.review > 0 || c.graded > c.returned ? "now" : c.graded > 0 ? "done" : "wait";
    return { pull, rubric, grade, review };
  };

  // an assignment is finished when every stage is: works pulled since the last return open it again
  const finished = (a) => !!a && !a.empty && Object.values(stageOf(a)).every((x) => x === "done");
  // a course's assignments that have works in their folder
  const pulledOf = (list) => (list || []).filter((a) => !a.empty && countsOf(a).pulled > 0);
  // the assignment a course is "at": the first pulled one not finished yet, else the last pulled, else the first slot
  const currentOf = (list) => {
    const real = pulledOf(list);
    return real.find((a) => !finished(a)) || real[real.length - 1] || (list || [])[0] || null;
  };

  // ---------- years and semesters (#201), as the current site picks them (website/app.js: periodsList, viewPeriod,
  // renderPickers, goToPeriod, chooseHTML and the default of loadLocal). The selection is {courseId, assignmentId,
  // year, semester, picking, memory}: `picking` = after a move to a year or semester without what was open, the
  // pickers ask "יש לבחור…" and nothing is chosen for the person; `memory` = the course name and assignment number
  // that were open, to come back to them in a period that has them ----------
  const SEMESTERS = ["A", "B", "C"];
  const SEM_TITLE = { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" };  // paths.SEMESTER_NAMES
  const periodKey = (p) => `${p.year}/${p.semester}`;
  // every year/semester of the folder, also one with no course yet (state.periods); an answer without them: the courses'
  const periodsOf = (state) => {
    const given = ((state && state.periods) || []).filter((p) => p && p.year && p.semester);
    const list = given.length ? given : coursesOf(state || {}).filter((c) => c.year && c.semester);
    return [...new Map(list.map((p) => [periodKey(p), { year: p.year, semester: p.semester }])).values()];
  };
  const yearsOf = (state) => [...new Set(periodsOf(state).map((p) => p.year))].sort();  // the oldest first
  const coursesIn = (state, period) => (period ? coursesOf(state).filter((c) => c.year === period.year && c.semester === period.semester) : []);
  const slotOf = (a) => { const m = /^Assignment (\d+)(?: - |$)/.exec((a && a.folder) || ""); return m ? Number(m[1]) : null; };
  // the assignment of the last pull, in whatever year and semester; else the first with works; else the first
  function lastPulled(state) {
    const all = (state && state.assignments) || [];
    return all.filter((a) => a.pulledAt).sort((x, y) => String(y.pulledAt).localeCompare(String(x.pulledAt)))[0]
      || all.find((a) => subsOf(a).length) || all[0] || null;
  }
  // the year and semester shown: the chosen course's (a course is chosen only in the period shown); with none, the
  // one picked; with nothing, the last period that has a course (else the last one)
  function viewPeriod(state, sel) {
    const ps = periodsOf(state), c = coursesOf(state || {}).find((x) => x.id === (sel && sel.courseId));
    if (c && c.year) return { year: c.year, semester: c.semester };
    if (sel && sel.year && SEMESTERS.includes(sel.semester) && ps.some((p) => p.year === sel.year)) return { year: sel.year, semester: sel.semester };
    const withCourses = ps.filter((p) => coursesIn(state, p).length);
    return (withCourses.length ? withCourses : ps).slice().sort((a, b) => periodKey(b).localeCompare(periodKey(a)))[0] || null;
  }
  // the selection after a load: what is chosen and still there stays; nothing chosen (the first load) = the last pull;
  // while picking, only what is gone is dropped (no default under the person's hands)
  function settle(state, sel) {
    const cs = coursesOf(state || {}), all = (state && state.assignments) || [];
    const has = (id) => all.find((a) => a.id === id) || null;
    if (!cs.length) return { ...sel, courseId: null, assignmentId: null };
    if (sel.picking) {
      const courseId = cs.some((c) => c.id === sel.courseId) ? sel.courseId : null;
      const a = has(sel.assignmentId);
      return { ...sel, courseId, assignmentId: a && a.courseId === courseId ? a.id : null };
    }
    let a = has(sel.assignmentId);
    if (!a && cs.some((c) => c.id === sel.courseId)) a = currentOf(cs.find((c) => c.id === sel.courseId).assignments);
    if (!a && !cs.some((c) => c.id === sel.courseId)) a = lastPulled(state);
    if (a) return { ...sel, courseId: a.courseId, assignmentId: a.id };
    const courseId = cs.some((c) => c.id === sel.courseId) ? sel.courseId : cs[cs.length - 1].id;
    return { ...sel, courseId, assignmentId: null, picking: true };  // a course with no assignment at all: pick one later
  }
  // a course from the picker or its card: the assignment it is "at" (currentOf), else wait for a pick
  function chooseCourse(state, sel, courseId) {
    const c = coursesOf(state || {}).find((x) => x.id === courseId);
    const a = c ? currentOf(c.assignments) : null;
    return { ...sel, ...(c ? { year: c.year, semester: c.semester } : {}), courseId: c ? c.id : null, assignmentId: a ? a.id : null, picking: !a };
  }
  // an assignment from the picker or a row: its course with it
  function chooseAssignment(state, sel, id) {
    const a = ((state && state.assignments) || []).find((x) => x.id === id);
    const c = a && coursesOf(state).find((x) => x.id === a.courseId);
    return a ? { ...sel, ...(c ? { year: c.year, semester: c.semester } : {}), courseId: a.courseId, assignmentId: a.id, picking: false } : sel;
  }
  // another year or semester: the same course and the same assignment number there if they exist; if not, the pickers
  // say "יש לבחור…" and do not choose for the person. A year has its three semesters even with no course in them
  function goToPeriod(state, sel, year, semester) {
    const here = viewPeriod(state, sel), cs = coursesOf(state || {});
    const sems = periodsOf(state).some((p) => p.year === year) ? SEMESTERS : [];
    const sem = sems.includes(semester) ? semester : here && sems.includes(here.semester) ? here.semester : sems[0];
    const open = cs.find((c) => c.id === sel.courseId);
    const memory = open ? { course: courseName(open.folder), number: slotOf(((state && state.assignments) || []).find((a) => a.id === sel.assignmentId)) }
      : sel.memory || null;
    const same = memory && memory.course ? cs.find((c) => c.year === year && c.semester === sem && courseName(c.folder) === memory.course) : null;
    const twin = same && memory.number != null ? same.assignments.find((a) => slotOf(a) === memory.number) : null;
    return { ...sel, year, semester: sem, memory, courseId: same ? same.id : null, assignmentId: twin ? twin.id : null, picking: !twin };
  }
  // the four pickers of the top bar: {year, semester, course, assignment}, each {options: [{value, label, selected,
  // placeholder}], disabled}. A course or assignment that is not in the period shown is a placeholder "יש לבחור…"
  function pickers(state, sel) {
    const here = viewPeriod(state, sel), years = yearsOf(state), courses = coursesIn(state, here);
    const course = courses.find((c) => c.id === sel.courseId) || null;
    const list = course ? course.assignments : [];
    const chosen = list.find((a) => a.id === sel.assignmentId) || null;
    const opt = (value, label, selected) => ({ value, label, selected: !!selected });
    const hold = (label) => ({ value: "", label, selected: true, placeholder: true });
    const none = (label) => [{ value: "", label, selected: true, placeholder: true }];
    return {
      period: here,
      year: { options: years.length ? years.map((y) => opt(y, y, here && y === here.year)) : none("אין שנים"), disabled: years.length < 2 },
      semester: { options: here ? SEMESTERS.map((x) => opt(x, SEM_TITLE[x], x === here.semester)) : none("אין סמסטרים"), disabled: !here },
      course: { options: [...(course ? [] : [hold(courses.length ? "יש לבחור קורס…" : "אין קורסים בסמסטר הזה")]),
        ...courses.map((c) => opt(c.id, c.name, course && c.id === course.id))], disabled: !courses.length },
      assignment: { options: [...(chosen ? [] : [hold(!course ? "יש לבחור קורס קודם" : list.length ? "יש לבחור מטלה…" : "אין מטלות בקורס")]),
        ...list.map((a) => opt(a.id, `${a.title || a.folder}${a.empty ? " (עוד לא נמשכה)" : ""}`, chosen && a.id === chosen.id))],
        disabled: !course || !list.length },
    };
  }
  const periodTitle = (p) => (p ? `${SEM_TITLE[p.semester] || p.semester} ${p.year}` : "");
  // what a page that needs a course or an assignment says while none is chosen: [head, line] (website/app.js chooseHTML)
  function chooseLine(state, sel) {
    const here = viewPeriod(state, sel), where = periodTitle(here), inPeriod = coursesIn(state, here);
    const c = inPeriod.find((x) => x.id === sel.courseId);
    if (!inPeriod.length) return [`אין עדיין קורסים ב${where}`, "אפשר לבחור שנה או סמסטר אחרים למעלה. קורס חדש נפתח באתר הנוכחי, בכפתור ״הוספה״."];
    if (!c) return ["יש לבחור קורס", `${where}: בוחרים קורס מהרשימה למעלה או מהכרטיסים.`];
    if (c.assignments.length) return ["יש לבחור מטלה", `${c.name}, ${where}: בוחרים מטלה מהרשימה למעלה או מהטבלה.`];
    return [`ב${c.name} עוד אין מטלות`, "מטלות נוספות לקורס באתר הנוכחי, בכפתור ״הוספה״."];
  }

  const gradesOf = (a) => subsOf(a).filter(isGraded).map((s) => s.score)
    .filter((x) => x !== null && x !== undefined && x !== "" && Number.isFinite(Number(x))).map(Number);
  const mean = (xs) => (xs.length ? round(xs.reduce((p, q) => p + q, 0) / xs.length, 1) : null);
  const median = (xs) => {
    if (!xs.length) return null;
    const s = [...xs].sort((p, q) => p - q), m = s.length >> 1;
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };

  // ---------- the cost line, ready-made comments, the activity log (F8, G6, H4) ----------
  // dashboard/usage.summary as the state carries it ({costUsd, runs, ...}) or null: one line, said once on the home and grade pages.
  // The figure is an API equivalent: grading runs on the person's own subscription and is not billed
  function usageLine(u) {
    if (!u) return "";
    const parts = [];
    if (u.runs) parts.push(`עלות הבדיקה עד עכשיו: $${u.costUsd} · ${u.runs} ריצות`);
    if (u.rubric && u.rubric.runs) parts.push(`${parts.length ? "בניית מחוונים" : "עלות בניית המחוונים עד עכשיו"}: $${u.rubric.costUsd}`);
    return parts.length ? `${parts.join(" · ")} · שווה ערך ל-API, לא חיוב` : "";
  }
  // ---------- the statistics screen and the lecturers' report (H2, H3) ----------
  // GET api/stats gives one entry per assignment of every semester (stats/compute.py: numbers only). An assignment's is the one
  // of its course id and folder: the same folder name in two semesters is two entries
  const statsOf = (list, a) => ((list || []).find((s) => a && s.course === a.courseFolder && s.folder === a.folder)) || null;
  const statNum = (x) => (x == null || !Number.isFinite(Number(x)) ? "—" : String(Number(x)));
  // the six tiles of the screen, as the current site's statsDetailHTML words them
  function statsTiles(S) {
    const g = S.grade || {}, k = S.counts || {}, max = Number(S.max_grade) || 0;
    return [
      { label: "נבדקו", value: `${k.graded ?? 0}/${k.submitted ?? 0}`, sub: k.submitted ? `${Math.round((100 * k.graded) / k.submitted)}% מההגשות` : "", warn: false },
      { label: "ממוצע", value: statNum(g.mean), sub: `מתוך ${statNum(max)}`, warn: false },
      { label: "חציון", value: statNum(g.median), sub: g.sd != null ? `סטיית תקן ${statNum(g.sd)}` : "", warn: false },
      { label: "עוברים", value: g.pass_pct != null ? `${g.pass_pct}%` : "—", sub: `ציון ${statNum(0.6 * max)} ומעלה`, warn: false },
      { label: "לבדיקה ידנית", value: String(k.needs_review ?? 0), sub: k.failed ? `${k.failed} נכשלו` : "מקרים לאדם", warn: (k.needs_review || 0) > 0 },
      { label: "אושרו", value: `${k.approved ?? 0}/${k.graded ?? 0}`, sub: "ציונים שאדם אישר", warn: false },
    ];
  }
  // the grade histogram: a bin that ends at 60% of the maximum or lower is low (red)
  const histBars = (S) => {
    const H = ((S.grade || {}).histogram) || { bins: [], counts: [] }, max = Number(S.max_grade) || 0;
    return H.bins.map((b, i) => ({ from: b.from, to: b.to, count: H.counts[i] || 0, low: b.to <= 0.6 * max }));
  };
  // the common mistakes of every question together, most common first (then the question), at most n
  const topMistakes = (S, n) => {
    const all = ((S && S.per_question) || []).flatMap((q) => (q.mistakes || []).map((m) => ({ text: m.text, q: q.index, count: m.count, pct: m.pct })))
      .sort((a, b) => b.count - a.count || a.q - b.q);
    return n == null ? all : all.slice(0, n);
  };
  const halfOf = (x) => Math.round(x * 2) / 2;
  // the mistakes the graded works of the assignment have per question, as website/app.js mistakeStats: how many works, and
  // what a mistake cost when it was the only one of its question (the median of those losses, in half points)
  function mistakeRows(a) {
    const qs = a.rubric || [], map = new Map();
    (a.subs || []).filter((s) => s.score != null && Array.isArray(s.mistakes) && s.mistakes.length).forEach((s) => s.mistakes.forEach((ms, qi) => (ms || []).forEach((text) => {
      const k = `${qi}|${text}`, e = map.get(k) || { q: qi, text, n: 0, losses: [] };
      e.n += 1;
      if (ms.length === 1 && s.q && qs[qi]) e.losses.push(Number(qs[qi].points) - Number(s.q[qi]));
      map.set(k, e);
    })));
    return [...map.values()].map((e) => {
      const known = ((qs[e.q] || {}).deductions || []).find((d) => d.text === e.text);
      return { q: e.q, text: e.text, count: e.n, ded: known ? known.points : e.losses.length ? halfOf(median(e.losses)) : null };
    }).sort((x, y) => y.count - x.count);   // stable: equal counts stay in the order they were first seen
  }
  // the common mistakes of one question: [{text, count}], the most common first, then by text
  const commonMistakes = (a, qi, limit = 8) => mistakeRows(a).filter((m) => m.q === qi)
    .map((m) => ({ text: m.text, count: m.count })).sort((x, y) => y.count - x.count || (x.text < y.text ? -1 : x.text > y.text ? 1 : 0)).slice(0, limit);
  // what a TA can pick for a note on question qi of work `sub`: the rubric's deductions, the assignment's common mistakes
  // (with their count), then the text Claude itself wrote on this work. At most 6. The same as website/app.js readyComments
  function readyComments(a, qi, sub) {
    const q = (a.rubric || [])[qi] || {}, out = new Map();
    (q.deductions || []).forEach((d) => out.set(d.text, { text: d.text, pts: d.points, src: "rubric", n: 0 }));
    mistakeRows(a).filter((m) => m.q === qi).slice(0, 8).forEach((m) => {
      if (out.has(m.text)) out.get(m.text).n = m.count;
      else out.set(m.text, { text: m.text, pts: m.ded, src: "common", n: m.count });
    });
    const mine = ((sub || {}).mistakes || [])[qi] || [];
    mine.forEach((t) => {
      if (!out.has(t)) out.set(t, { text: t, pts: mine.length === 1 && sub.q ? Number(q.points) - Number(sub.q[qi]) : null, src: "claude", n: 0 });
    });
    return [...out.values()].slice(0, 6);
  }
  // the assignment's log (actions._activity: pulls, grade files, returns, grade edits), newest first
  const activity = (a, limit = Infinity) => ((a && a.log) || []).map((l) => ({ at: l.at, kind: l.kind, text: l.text, actor: l.actor || "" }))
    .sort((x, y) => String(y.at || "").localeCompare(String(x.at || ""))).slice(0, limit);

  const FILTERS =["all", "todo", "seen", "person", "edited", "sel"];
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

  const deductOf = (m) => Number(m && m.deduct) || 0;
  // a mark's part is its question's label; spaces don't count (the current site's normLabel)
  const normLabel = (t) => String(t ?? "").replace(/\s+/g, "");
  // the sections' names in a narrow place: "8א" for "דף וקטורים 8א" when every one of them is of the same sheet; else as they are
  function shortLabels(labels) {
    const m = (labels || []).map((l) => /^(.*\S)\s+(\d+\s*[א-ת]?)$/.exec(String(l)));
    return m.length && m.every((x) => x && x[1] === m[0][1]) ? m.map((x) => x[2]) : [...(labels || [])];
  }
  const questionOf = (a, part) => {
    const want = normLabel(part);
    return want ? ((a && a.rubric) || []).findIndex((q) => normLabel(q.label) === want) : -1;
  };

  // new points per question after the editor's changes; edits: {i, deduct} | {i, remove:true} | {add:true, part, deduct}.
  // A question moves by what its notes take now against what they took (points the notes don't explain stay). A question
  // at 0 whose notes take more than its points was cut at 0: it stays at 0 until they take less, then it is its points
  // minus them. A question no edit touches keeps its points.
  function pointsAfterEdits(a, sub, edits) {
    const rubric = (a && a.rubric) || [];
    const q = rubric.map((_, i) => Number((sub.q || [])[i]) || 0);
    const marks = sub.marks || [];
    const taken = rubric.map(() => 0);  // what the notes take from each question before the edits
    marks.forEach((m) => { const qi = questionOf(a, m.part); if (qi >= 0) taken[qi] += deductOf(m); });
    const after = [...taken], touched = new Set();
    const move = (qi, by) => { if (qi >= 0) { after[qi] += by; touched.add(qi); } };
    for (const e of edits || []) {
      if (e.add) { move(questionOf(a, e.part), Number(e.deduct) || 0); continue; }
      const m = marks[e.i];
      if (!m) continue;
      move(questionOf(a, m.part), (e.remove ? 0 : Number(e.deduct) || 0) - deductOf(m));
    }
    return q.map((p, i) => {
      if (!touched.has(i)) return round(p, 2);
      const full = Number(rubric[i].points) || 0, start = p === 0 && taken[i] > full ? full : p + taken[i];
      return round(Math.min(full, Math.max(0, start - after[i])), 2);
    });
  }

  // ---------- the review of one work: a draft of the person's changes, and the body of POST api/review ----------
  // the works of the review page: graded ones, and ones that need a person (also when their grading failed)
  const reviewable = (a) => subsOf(a).filter((s) => isGraded(s) || kindSet(s));

  // a mark's box in thousandths of its page. One thinner than 5 is widened around its middle, as
  // grade_edit._move_marks needs (website/app.js wide/sendBox, copied)
  const BOX = ["x0", "y0", "x1", "y1"], MIN_BOX = 5;
  const wide = (lo, hi) => {
    if (hi - lo >= MIN_BOX) return [lo, hi];
    const at = Math.min(1000 - MIN_BOX, Math.max(0, (lo + hi - MIN_BOX) / 2));
    return [at, at + MIN_BOX];
  };
  const sendBox = (b) => { const [x0, x1] = wide(b.x0, b.x1), [y0, y1] = wide(b.y0, b.y1); return { x0, y0, x1, y1 }; };

  // a note of my own, placed by a click at (x, y) of the page: 220 x 48 around it, kept inside the page
  const NEW_W = 220, NEW_H = 48;
  function newBox(x, y) {
    const at = (v, size) => round(Math.min(1000 - size, Math.max(0, Number(v) - size / 2)), 1);
    const x0 = at(x, NEW_W), y0 = at(y, NEW_H);
    return { x0, y0, x1: x0 + NEW_W, y1: y0 + NEW_H };
  }

  // a click at (cx, cy) of a page whose box is r (getBoundingClientRect): its place in thousandths, inside the page
  function pointAt(r, cx, cy) {
    if (!r || !r.width || !r.height) return null;
    const at = (v) => round(Math.min(1000, Math.max(0, v)), 1);
    return { x: at((1000 * (cx - r.left)) / r.width), y: at((1000 * (cy - r.top)) / r.height) };
  }
  // the points a note takes, one step of the stepper: half points, from 0 to the question's points
  const stepDeduct = (cur, by, max) => Math.min(Number(max) || 0, Math.max(0, Math.round(((Number(cur) || 0) + by) * 2) / 2));

  // the same note text with other spaces is the same note (the server compares " ".join(text.split()))
  const noteText = (t) => String(t ?? "").split(/\s+/).filter(Boolean).join(" ");

  // A draft: {base: subSig(sub) when the editing began, edits: {i: {text?, deduct?, remove?}}, adds: [{page, x0..y1, text,
  // part, deduct}], feedback?}. What changed in an edit of mark i (nothing: null).
  function editOf(sub, d, i) {
    const e = d && d.edits && d.edits[i], m = (sub.marks || [])[i];
    if (!e || !m) return null;
    if (e.remove) return { remove: true };
    const out = {};
    if (e.text !== undefined && noteText(e.text) && noteText(e.text) !== noteText(m.text)) out.text = String(e.text).trim();
    if (e.deduct !== undefined && Number(e.deduct) !== deductOf(m)) out.deduct = Number(e.deduct);
    return Object.keys(out).length ? out : null;
  }
  const editedIndexes = (sub, d) => Object.keys((d && d.edits) || {}).map(Number).filter((i) => Number.isInteger(i))
    .sort((p, q) => p - q).filter((i) => editOf(sub, d, i));

  // the edits for pointsAfterEdits: a note's new points, a removed note, a note of my own
  function draftEdits(sub, d) {
    const out = editedIndexes(sub, d).map((i) => {
      const e = editOf(sub, d, i);
      return e.remove ? { i, remove: true } : e.deduct !== undefined ? { i, deduct: e.deduct } : null;
    }).filter(Boolean);
    return out.concat(((d && d.adds) || []).map((x) => ({ add: true, part: x.part, deduct: Number(x.deduct) || 0 })));
  }

  // `marks` of POST api/review, as website/app.js movedMarks sends them: every changed mark with its box and `was` (where it
  // was when the page was shown: the server refuses when the work changed since), then the notes of my own ("add")
  function markItems(sub, d) {
    const marks = sub.marks || [];
    const edited = editedIndexes(sub, d).map((i) => ({ i, ...sendBox(marks[i]), was: BOX.map((k) => marks[i][k]), ...editOf(sub, d, i) }));
    const added = ((d && d.adds) || []).map((x) => ({ add: true, page: x.page, x0: x.x0, y0: x.y0, x1: x.x1, y1: x.y1,
      text: String(x.text ?? "").trim(), part: x.part, deduct: Number(x.deduct) || 0 }));
    return edited.concat(added);
  }

  const feedbackOf = (sub, d) => (d && typeof d.feedback === "string" ? d.feedback : (sub.feedback ?? "") || "");
  const isChanged = (sub, d) => !!d && (!!d.handedChanged || markItems(sub, d).length > 0 || feedbackOf(sub, d) !== ((sub.feedback ?? "") || ""));

  // An assignment whose Moodle grade is by what was handed in (coursePolicy): which questions of the rubric were, as
  // website/app.js draft().handed has it (a work without the data: all of them). Any other assignment: null
  function handedOf(a, sub) {
    const rubric = (a && a.rubric) || [], got = sub && sub.submitted;
    if (!(a && a.coursePolicy)) return null;
    return rubric.map((_, i) => (Array.isArray(got) && got.length === rubric.length ? !!got[i] : true));
  }

  // the body of POST api/review: the points after the changes, the work's own comments, the feedback and the marks.
  // `submitted` as website/app.js sends it: by submission, while the work has no course grade yet (nobody here changes it)
  function reviewBody(a, sub, d) {
    const handed = handedOf(a, sub);
    return {
      course: a.courseFolder, assignment: a.folder, number: sub.id,
      points: pointsAfterEdits(a, sub, draftEdits(sub, d)), comments: sub.comments || [], feedback: feedbackOf(sub, d),
      marks: markItems(sub, d),
      ...(d && d.handedChanged && d.handed ? { submitted: d.handed.slice() } : handed && sub.courseGrade == null ? { submitted: handed } : {}),
    };
  }

  // the answer saved fewer of the notes sent than it was sent: "old" (a server with no marks_moved), "short", or ""
  const marksShort = (sent, r) => (!sent ? "" : !r || r.marks_moved == null ? "old" : r.marks_moved < sent ? "short" : "");

  // After a partial save (409, grade_edit.EditIncomplete: the places before the failed one were written): the body to
  // save again, or null. `before` is the work the body was made from, `now` the work as the system has it now.
  // The notes file is written at once, so its marks are either as they were (the same body again) or as this save
  // left them (the same points, comments and feedback, and no marks: sending them again would add a note twice, and a
  // removed note's place in the list now holds another one). Anything else (regraded, saved elsewhere): null.
  const near = (m, b) => BOX.every((k) => Math.abs(Number(m[k]) - Number(b[k])) < 0.5);
  const sameNums = (xs, ys) => xs.length === ys.length && xs.every((x, k) => Math.abs((Number(x) || 0) - (Number(ys[k]) || 0)) < 0.01);
  function resendBody(sent, before, now) {
    if (!sent || !before || !now) return null;
    const q = now.q || [];
    if (!sameNums(q, before.q || []) && !sameNums(q, sent.points || [])) return null;
    const old = before.marks || [], cur = now.marks || [], items = sent.marks || [];
    const same = (list) => list.length === cur.length
      && list.every((m, j) => Number(cur[j].page) === Number(m.page) && near(cur[j], m) && deductOf(cur[j]) === deductOf(m));
    if (same(old)) return sent;
    const byI = new Map(items.filter((x) => !x.add).map((x) => [x.i, x])), after = [];
    old.forEach((m, i) => {
      const it = byI.get(i);
      if (it && it.remove) return;
      after.push(it ? { page: m.page, x0: it.x0, y0: it.y0, x1: it.x1, y1: it.y1, deduct: it.deduct !== undefined ? it.deduct : m.deduct } : m);
    });
    items.filter((x) => x.add).forEach((x) => after.push(x));
    return same(after) ? { ...sent, marks: [] } : null;
  }

  // what a draft was made on: a work whose marks, points, grade, feedback or comments changed since is another work
  const subSig = (sub) => JSON.stringify([sub.q || [], sub.marks || [], sub.score ?? null, sub.feedback ?? null, sub.comments || []]);

  // the grade of these points, as grading.compute_grade gives it (each point to half a point first, as the server does)
  function gradeFor(a, pts) {
    const rubric = (a && a.rubric) || [];
    const full = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0);
    if (!full) return 0;
    const sum = (pts || []).reduce((p, x) => p + Math.floor((Number(x) || 0) * 2 + 0.5) / 2, 0);
    return Math.floor((sum / full) * (Number(a.maxGrade) || 100) + 0.5);
  }

  // why nothing of this work can be saved from here ("" = something can): no rubric, being graded
  function baseBlock(a, sub) {
    const rubric = (a && a.rubric) || [];
    if (a && a.noRubric) return `אין ציונים בלי מחוון: ${a.noRubric}`;
    if (!rubric.length) return "למטלה אין מחוון עם ניקוד לכל סעיף, ולכן אין כאן ניקוד לשמור.";
    if (sub.status === "grading") return "העבודה נבדקת עכשיו במחשב הזה. אפשר לשמור אחרי שהבדיקה שלה מסתיימת.";
    return "";
  }
  // the work has no points per question yet: its grading failed or never finished ("המערכת התלבטה")
  const noPoints = (a, sub) => {
    const q = sub.q || [];
    return sub.score == null || q.length !== ((a && a.rubric) || []).length || q.some((x) => !Number.isFinite(Number(x)));
  };
  const FIRST_FIRST = "לעבודה הזו עוד אין ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה): קודם נותנים לה ציון ראשון, בטופס שבצד.";
  // why a note's change can't be saved from here ("" = it can): the blocks above, no points to start from, over the rubric
  function saveBlock(a, sub, pts) {
    const rubric = (a && a.rubric) || [];
    const base = baseBlock(a, sub);
    if (base) return base;
    if (noPoints(a, sub)) return FIRST_FIRST;
    const over = rubric.map((r, i) => ({ r, p: Number((pts || [])[i]) || 0 })).filter((x) => x.p > Number(x.r.points));
    return over.length ? `הניקוד עובר את המחוון: ${over.map((x) => `הניקוד של ${x.r.label} (${x.p}) עובר את המחוון (${x.r.points})`).join("; ")}. `
      + "כנראה העבודה נבדקה לפי חלוקה אחרת של הניקוד; נותנים לה ניקוד מחדש בבדיקה הידנית באתר הנוכחי." : "";
  }

  // ---------- a first grade: a work with no points per question yet (website/app.js draft() and saveReview) ----------
  // the first-grade form shows: a rubric with points, the work not being graded now, and no points per question yet
  const firstGrade = (a, sub) => !!a && !!sub && !baseBlock(a, sub) && noPoints(a, sub);
  // the form as website/app.js draft() starts it: a work with no grade starts from the rubric's points (the person takes
  // off), one with a grade from its own points (0 where it has none); its comments, mistakes and feedback; what was
  // handed in under a course policy (handedOf). base: the work it was made on (subSig)
  function firstDraft(a, sub) {
    const rubric = (a && a.rubric) || [], fresh = sub.score == null, q = sub.q || [];
    return {
      base: subSig(sub),
      points: rubric.map((r, i) => (fresh ? Number(r.points) || 0 : Number.isFinite(Number(q[i])) && q[i] != null ? Number(q[i]) : 0)),
      comments: rubric.map((_, i) => String((sub.comments || [])[i] || "")),
      mistakes: rubric.map((_, i) => (Array.isArray((sub.mistakes || [])[i]) ? [...sub.mistakes[i]] : [])),
      feedback: String(sub.feedback || ""),
      handed: handedOf(a, sub),
      handedChanged: false,
    };
  }
  // a number typed for a question: half points, from 0 to its points (the stepper of website/app.js); "" or not a number: null
  function halfPoint(v, max) {
    const t = String(v ?? "").trim(), x = t === "" ? NaN : Number(t);
    if (!Number.isFinite(x)) return null;
    return Math.min(Number(max) || 0, Math.max(0, Math.round(x * 2) / 2));
  }
  // why the form can't be sent ("" = it can): a question with no number, or one outside 0 to its points
  function firstCheck(a, d) {
    for (const [i, q] of ((a && a.rubric) || []).entries()) {
      const p = d.points[i];
      if (typeof p !== "number" || !Number.isFinite(p)) return `חסר ניקוד ל${q.label}.`;
      if (p < 0 || p > Number(q.points)) return `הניקוד של ${q.label} צריך להיות בין 0 ל-${q.points}.`;
    }
    return "";
  }
  // the body of POST api/review for a first grade, as website/app.js saveReview sends it: points, comments, feedback,
  // mistakes, reason, marks (none moved), and `submitted` when the person changed what was handed in or the work has no
  // course grade yet (a failed work: the first grade is a person's)
  function firstBody(a, sub, d) {
    return {
      course: a.courseFolder, assignment: a.folder, number: sub.id,
      points: d.points.map(Number), comments: d.comments.slice(), feedback: d.feedback,
      mistakes: d.mistakes.map((m) => m.slice()), reason: "", marks: [],
      ...(a.coursePolicy && d.handed && (d.handedChanged || sub.courseGrade == null) ? { submitted: d.handed.slice() } : {}),
    };
  }
  // the form differs from how it started on this work
  const firstDirty = (a, sub, d) => {
    if (!d) return false;
    const pick = (x) => JSON.stringify([x.points, x.comments, x.feedback, x.handed]);
    return pick(d) !== pick(firstDraft(a, sub));
  };
  // "הגשה לא תקינה: ציון 0" (website/app.js data-rv-zero-all): 0 in every question, no mistakes, nothing handed in
  const firstZero = (d) => ({ ...d, points: d.points.map(() => 0), mistakes: d.mistakes.map(() => []),
    ...(d.handed ? { handed: d.handed.map(() => false), handedChanged: true } : {}) });
  // the questions of a course policy, grouped (website/app.js courseGroups): {name, at: indexes of the rubric}
  const courseGroups = (a) => {
    const out = [];
    ((a && a.coursePolicy && a.coursePolicy.groups) || []).forEach((g, i) => {
      let x = out.find((y) => y.name === g);
      if (!x) out.push(x = { name: g, at: [] });
      x.at.push(i);
    });
    return out;
  };
  // a question pressed in "מה הוגש" (website/app.js data-rv-handed): "all" hands in everything, a group index flips it
  function handedSet(a, d, which) {
    if (!d.handed) return d;
    let handed;
    if (which === "all") handed = d.handed.map(() => true);
    else {
      const g = courseGroups(a)[Number(which)];
      if (!g) return d;
      const to = !g.at.some((i) => d.handed[i]);
      handed = d.handed.slice();
      g.at.forEach((i) => { handed[i] = to; });
    }
    return { ...d, handed, handedChanged: true };
  }
  // "מה הוגש" on a graded work: the draft with what was handed in seeded from the work when it has none yet, then the
  // question pressed (handedSet). An assignment with no course policy: the draft as it was
  function reviewHanded(a, sub, d, which) {
    if (d && d.handed) return handedSet(a, d, which);
    const handed = handedOf(a, sub);
    return handed ? handedSet(a, { ...d, handed }, which) : d;
  }
  // the grade that goes to Moodle under a course policy, as website/app.js courseOf (moodle/grades.course_grade): each
  // question an equal part, whole when any of its parts was handed in ("any") or by the share handed in ("share").
  // null: Moodle gets the rubric's grade
  function courseOf(a, sub, d) {
    if (!(a && a.coursePolicy) || !d.handed) return null;
    if (!d.handedChanged && sub.courseGrade != null) return sub.courseGrade;
    if (sub.courseWhy) return 0;
    const groups = courseGroups(a), any = a.coursePolicy.perQuestion === "any", max = a.maxGrade || 100;
    if (!groups.length) return 0;
    const total = groups.reduce((acc, g) => {
      const n = g.at.filter((i) => d.handed[i]).length;
      return acc + (max / groups.length) * (any ? (n ? 1 : 0) : n / g.at.length);
    }, 0);
    return Math.floor(total + 0.5 + 1e-9);
  }

  // A save the server wrote only partly (409, grade_edit.EditIncomplete): `updated` names the places written, in order
  // (database, marked_pdf, notes, grades_csv, moodle_table, stats_db). With grades_csv among them the grade that goes
  // to Moodle is saved: Grades by <name>.csv, from which the table for Moodle is built again at the latest by the upload
  const GRADE_TARGET = "grades_csv";
  const partialSaved = (data) => !!data && Array.isArray(data.updated) && data.updated.includes(GRADE_TARGET);
  const partialTitle = (saved) => (saved ? "נשמר חלקית: הציון נשמר, וממנו הוא יעלה למודל. חלק מהמקומות האחרים עוד לא עודכנו."
    : "נשמר חלקית: הציון עוד לא נשמר.");

  // The keys "<assignment id>:<work id>" of `obj` whose work is no longer in the state (it left the folder, or its
  // assignment did): a draft or a retry of it can never be saved, and would hold the page as "not saved" for ever
  function goneKeys(state, obj) {
    const live = new Set();
    ((state && state.assignments) || []).forEach((a) => subsOf(a).forEach((s) => live.add(`${a.id}:${s.id}`)));
    return Object.keys(obj || {}).filter((k) => !live.has(k));
  }
  // the same for what is kept per assignment (a key draft)
  const goneAssignments = (state, obj) => {
    const live = new Set(((state && state.assignments) || []).map((a) => String(a.id)));
    return Object.keys(obj || {}).filter((k) => !live.has(k));
  };

  // ---------- the rubric page: the lecturer's official key (website/app.js keyDraft, officialKeyPanel, saveOfficialKey) ----------
  const KEY_ACCEPT = ".pdf,.png,.jpg,.jpeg,.docx,.txt,.md";
  const KEY_REMOVE_CONFIRM = "להוציא את המכוון מהבדיקה? הקבצים לא נמחקים: הם עוברים לתיקייה Earlier official keys.";
  // the questions the key gives points to: the rubric's, else the assignment's question labels with no points
  const keyQuestions = (a) => (a && Array.isArray(a.rubric) && a.rubric.length ? a.rubric
    : ((a && a.questionLabels) || []).map((l) => ({ label: l, points: 0 })));
  // a draft of the key from the one the system has: no file, its text, its points
  const keyDraft = (a) => {
    const k = a && a.officialKey;
    return { file: null, text: (k && k.text) || "", points: { ...((k && k.points) || {}) } };
  };
  // the questions with points from neither the key nor the rubric: no grades without them
  const keyMissing = (a, d) => keyQuestions(a).filter((q) => !(Number(d.points[q.label]) > 0) && !(q.points > 0));
  const keyHint = (a, d) => {
    const m = keyMissing(a, d);
    return m.length ? `אין ציונים בלי ניקוד לכל שאלה: חסר ל${m.map((q) => q.label).join(", ")}.` : "ריק = הניקוד מהמחוון.";
  };
  // a file's bytes as base64, in chunks of 0x8000 (String.fromCharCode.apply takes only so many arguments), as app.js
  function b64(bytes, toB64) {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return (toB64 || ((s) => btoa(s)))(bin);
  }
  // the points typed, as the server takes them: an empty one is left out, the rest are numbers
  const keyPoints = (points) => Object.fromEntries(Object.entries(points || {}).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, Number(v)]));
  // the body of POST api/official-key (website/app.js saveOfficialKey): {remove}, or the file (its name and base64),
  // the text and the points. file: {name, data} with data already base64, or null
  function keyBody(a, d, { remove = false, file = null } = {}) {
    const body = { course: a.courseFolder, assignment: a.folder };
    if (remove) { body.remove = true; return body; }
    if (file) Object.assign(body, { fileName: file.name, data: file.data });
    body.text = d.text;
    body.points = keyPoints(d.points);
    return body;
  }
  // the draft differs from the key the system has: a file chosen, another text, other points
  const keyDirty = (a, d) => {
    if (!d) return false;
    const pts = (p) => JSON.stringify(Object.entries(keyPoints(p)).sort((x, y) => (x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : 0)));
    const was = keyDraft(a);
    return !!d.file || d.text !== was.text || pts(d.points) !== pts(was.points);
  };

  // ---------- the grading instructions and Claude, saved in this browser as the current site saves them ----------
  // website/app.js: localStorage "ac:instr.grade" is the text (a string); "ac:claude" the whole object {model, parallel,
  // sendSolution} (state.claude, written whole by setPath/persistSetting on every change). The two sites read each other's
  const GRADE_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"];
  const claudeOf = (saved) => (saved && typeof saved === "object" && !Array.isArray(saved) ? saved : GRADE_CLAUDE);
  // one setting changed: the same object with that key (as the current site's setPath does)
  const claudeWith = (saved, key, value) => ({ ...claudeOf(saved), [key]: value });
  // how many in parallel, as the field allows: a whole number from 1 to 20
  const parallelOf = (v) => { const n = Math.round(Number(v)); return Number.isFinite(n) ? Math.min(20, Math.max(1, n)) : 1; };

  // A text with commands, file names and keys in it (the server's NO_KEY): its parts, each command or key marked ltr,
  // so that inside a Hebrew line "ANTHROPIC_API_KEY=..." does not show as "...=ANTHROPIC_API_KEY"
  const LTR_RE = /(claude auth login|ANTHROPIC_API_KEY=\S*|\.env\b|start\.(?:bat|sh)\b)/;
  const ltrParts = (text) => String(text ?? "").split(LTR_RE).map((t, i) => ({ t, ltr: i % 2 === 1 })).filter((p) => p.t);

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

  // what moodle/course_settings.py reads as a number (_num: not a bool, finite), and what save takes (0 to 100)
  const isNum = (v) => typeof v === "number" && Number.isFinite(v);
  const inRange = (v) => isNum(v) && v >= 0 && v <= 100;
  const validRow = (r) => !!r && typeof r === "object" && isNum(r.from) && isNum(r.to);

  // same rule as moodle/course_settings.moodle_grade, bad values too: "fixed" without a number and an unknown mode are
  // "grade"; a table row that is not a dict with a numeric from and to is skipped; of the rows with the largest "from"
  // not above the grade, the larger "to" (the server sorts by (from, to) and takes the last). `max` is unused
  function moodleGrade(settings, grade, max) { // eslint-disable-line no-unused-vars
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

  // ---------- the course settings page (moodle/course_settings.py: DEFAULT, LEVELS, MODES, save) ----------
  const CS_LEVELS = ["lenient", "normal", "strict"], CS_MODES = ["grade", "fixed", "share", "table", "none"];
  const CS_MAX = { learned: 200, learnedText: 500, freeText: 5000 };
  const chars = (s) => [...String(s)].length;  // as Python's len: an emoji is one

  // The form, from GET api/new/course-settings (course_settings.read: DEFAULT with the newest file over it, not checked).
  // A value grading or Moodle doesn't know shows as the one in effect (grading/course_rules.text, moodle_grade): an
  // unknown level is normal, an `ignore` not exactly true is off, an unknown mode, "fixed" without a number and "table"
  // without a row are "grade", a row or a rule they skip is not there. A copy: the form never changes what was read
  function csDraft(r) {
    r = r && typeof r === "object" ? r : {};
    const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
    const ig = obj(r.ignore), m = obj(r.moodle), free = obj(r.free);
    const table = (Array.isArray(m.table) ? m.table : []).filter(validRow).map((x) => ({ from: x.from, to: x.to }));
    let mode = CS_MODES.includes(m.mode) ? m.mode : "grade";
    if ((mode === "fixed" && !isNum(m.fixed)) || (mode === "table" && !table.length)) mode = "grade";
    return {
      level: CS_LEVELS.includes(r.level) ? r.level : "normal",
      ignore: { calc: ig.calc === true, copy: ig.copy === true },
      moodle: { mode, fixed: isNum(m.fixed) ? m.fixed : null, table },
      learned: (Array.isArray(r.learned) ? r.learned : []).filter((x) => x && typeof x === "object" && nonBlank(x.text))
        .map((x) => ({ text: x.text, at: typeof x.at === "string" ? x.at : "", by: typeof x.by === "string" ? x.by : "" })),
      free: { text: typeof free.text === "string" ? free.text : "" },
    };
  }

  // The body's `settings` for POST api/new/course-settings: exactly the keys save takes. The fixed grade and the table
  // of a mode that is not chosen go along only when save would take them (so switching back finds them), and are
  // never a reason to refuse: nobody sees them
  function csBody(d) {
    const m = d.moodle, row = (r) => ({ from: r.from, to: r.to });
    const fixed = m.mode === "fixed" ? (isNum(m.fixed) ? m.fixed : null) : inRange(m.fixed) ? m.fixed : null;
    const table = m.mode === "table" ? m.table.map(row) : m.table.filter((r) => inRange(r.from) && inRange(r.to)).map(row);
    return {
      level: d.level, ignore: { calc: d.ignore.calc === true, copy: d.ignore.copy === true }, moodle: { mode: m.mode, fixed, table },
      learned: d.learned.map((x) => ({ text: String(x.text ?? "").trim(), at: String(x.at ?? ""), by: String(x.by ?? "") })),
      free: { text: String(d.free.text ?? "") },
    };
  }

  // Why save would refuse this body ("" = it takes it): course_settings._validate's refusals, in its words, and a few
  // more of the page's, so that what is saved does what it says: "fixed" with no grade and "table" with no row (Moodle
  // would get the grade itself), two rows from the same grade (only one of them counts), a rule with no text (grading
  // skips it). A row whose "from" is above its "to" is fine: from 50 and up, 1 in Moodle
  function csCheck(b) {
    const range = "צריך להיות מספר בין 0 ל-100";
    if (!CS_LEVELS.includes(b.level)) return `רמת הבדיקה לא תקינה: ${CS_LEVELS.join(" / ")}`;
    for (const k of ["calc", "copy"]) if (typeof b.ignore[k] !== "boolean") return `ההגדרה ״התעלמות״ (${k}) צריכה להיות כן או לא`;
    const m = b.moodle;
    if (!CS_MODES.includes(m.mode)) return `מצב ההעלאה למודל לא תקין: ${CS_MODES.join(" / ")}`;
    if (m.mode === "fixed" && m.fixed == null) return "בחרתם ציון קבוע במודל: כתבו אותו, מספר בין 0 ל-100.";
    if (m.fixed != null && !inRange(m.fixed)) return `הציון הקבוע: ${range}`;
    if (m.mode === "table" && !m.table.length) return "בטבלת ההמרה אין אף שורה: מוסיפים שורה, או בוחרים דרך אחרת.";
    for (const [i, r] of m.table.entries()) {
      if (!inRange(r.from)) return `טבלת ההמרה, שורה ${i + 1}: הציון בבדיקה ${range}`;
      if (!inRange(r.to)) return `טבלת ההמרה, שורה ${i + 1}: הציון במודל ${range}`;
    }
    if (m.mode === "table") {
      const seen = new Set();
      for (const r of m.table) {
        if (seen.has(r.from)) return `בטבלת ההמרה יש שתי שורות מציון ${r.from}: משאירים אחת.`;
        seen.add(r.from);
      }
    }
    if (b.learned.length > CS_MAX.learned) return `יש יותר מדי כללים: ${b.learned.length}, עד ${CS_MAX.learned}.`;
    for (const [i, x] of b.learned.entries()) {
      if (!nonBlank(x.text)) return `כלל ${i + 1} ריק: כותבים אותו או מוחקים אותו.`;
      if (chars(x.text) > CS_MAX.learnedText) return `כלל ${i + 1} ארוך מדי: ${chars(x.text)} תווים, עד ${CS_MAX.learnedText}.`;
    }
    if (chars(b.free.text) > CS_MAX.freeText) return `המלל החופשי ארוך מדי: ${chars(b.free.text)} תווים, עד ${CS_MAX.freeText}.`;
    return "";
  }

  // the form differs from what was read (no form: no)
  const csDirty = (d, read) => !!d && JSON.stringify(csBody(d)) !== JSON.stringify(csBody(csDraft(read)));

  // The table as Moodle gets it: each row from its grade until the next row's ("until" null: and up), the same grade
  // twice is the larger "to"; `under`: grades below the first row go as they are (null: the first row starts at 0)
  function tableRanges(table) {
    const rows = (Array.isArray(table) ? table : []).filter(validRow).slice().sort((p, q) => p.from - q.from || p.to - q.to);
    const one = [];
    rows.forEach((r) => { if (one.length && one[one.length - 1].from === r.from) one[one.length - 1] = r; else one.push(r); });
    return { under: one.length && one[0].from > 0 ? one[0].from : null,
      rows: one.map((r, i) => ({ from: r.from, until: i + 1 < one.length ? one[i + 1].from : null, to: r.to })) };
  }

  // a grade as the grades files write a converted one (grades._written, f"{x:g}": six significant digits, no ".0")
  const gNum = (x) => (isNum(x) ? Number(x.toPrecision(6)) : x);

  // a few grades and what Moodle gets for each (moodleGrade, as written); null under share: there the grade is by what
  // was handed in
  const MOODLE_SAMPLES = [100, 85, 60, 30, 0];
  const moodleSamples = (s) => (moodleGrade(s, 0) === null ? null : MOODLE_SAMPLES.map((grade) => ({ grade, moodle: gNum(moodleGrade(s, grade)) })));

  // a grade typed into the preview ("נסו ציון") and what Moodle gets for it, or null when nothing goes up: grades.to_moodle
  // converts only a grade Moodle would take (schema.valid_grade: a number from 0 to the assignment's max), and a
  // converted grade above the max is held back too; null under share as well (there it is by what was handed in)
  function moodleTry(s, raw, max = 100) {
    const t = String(raw ?? "").trim(), g = t === "" ? NaN : Number(t);
    if (!Number.isFinite(g) || g < 0 || g > max) return null;
    const got = moodleGrade(s, g);
    return isNum(got) && got >= 0 && got <= max ? gNum(got) : null;
  }

  // The names of the course's assignments that keep a Moodle policy of their own, from `ownPolicy` in GET
  // api/new/course-settings (dashboard/new_api._own_policy: a truthy moodle_grade in Assignment details.json, which
  // grades.to_moodle leaves out of the course's setting): "הגשה N" by its slot, else its title up to " - ", else its
  // folder. null when the answer has no list (an older server): the page then says nothing rather than guess
  function ownMoodlePolicy(list) {
    if (!Array.isArray(list)) return null;
    return list.filter((x) => x && typeof x === "object").map((x) => (Number.isInteger(x.slot) && x.slot >= 0 ? `הגשה ${x.slot}`
      : String(x.title || "").split(" - ")[0].trim() || String(x.folder || "")));
  }

  // ---------- "רק הערות, בלי ציון" (course_settings mode "none", grades.feedback_only) ----------
  // The return draws its grades line from the course's settings, not from the server: no grade goes up, and that is no error
  const NO_GRADES_LINE = "הקורס מוגדר 'רק הערות': לא עולים ציונים למודל";
  // the course says "only comments" for this assignment: mode none, and the assignment has no Moodle policy of its own
  // (`own`: ownPolicy of GET course-settings; none known = none of its own, as the server's list says when it is there)
  const feedbackOnly = (settings, own, folder) => !!settings && typeof settings === "object" && !!settings.moodle
    && settings.moodle.mode === "none" && !(Array.isArray(own) && own.some((x) => x && x.folder === folder));
  // the works already graded in the course's assignments that follow its setting: their marked PDFs keep the summary page
  // they were drawn with (grade and points) until they are graded again
  const gradedBefore = (asgs, own) => (Array.isArray(asgs) ? asgs : [])
    .filter((A) => A && !(Array.isArray(own) && own.some((x) => x && x.folder === A.folder)))
    .reduce((n, A) => n + countsOf(A).graded, 0);

  // ---------- "Claude, מה הבנת?" (POST api/new/course-settings/understand, dashboard/new_understand.py) ----------
  // the settings Claude may name, as the server checks them (new_understand.KNOWN): the key, and the values save takes
  const UND_KEYS = { level: CS_LEVELS, "ignore.calc": [true, false], "ignore.copy": [true, false], "moodle.mode": CS_MODES };
  const UND_KIND = { rule: "כלל לבדיקה", setting: "הגדרה", question: "לא ברור" };
  const UND_UNCLEAR = "לא ברור מה הכוונה בשורה הזו.";
  const undSetting = (x) => (!!x && typeof x === "object" && Object.prototype.hasOwnProperty.call(UND_KEYS, x.key)
    && UND_KEYS[x.key].includes(x.value) ? x : null);
  // the server's answer as rows: {line, kind, label (the kind's word), note, setting (or null), text ("setting → value")}.
  // What the page can't apply is unclear, never a setting (the server already checks it; this page does not trust a
  // bad answer either); a line with no text is left out
  function understandRows(answer) {
    const items = answer && typeof answer === "object" && Array.isArray(answer.items) ? answer.items : [];
    return items.filter((x) => x && typeof x === "object" && nonBlank(x.line)).map((x) => {
      const setting = x.kind === "setting" ? undSetting(x.setting) : null;
      const kind = setting ? "setting" : x.kind === "rule" ? "rule" : "question";
      const note = typeof x.note === "string" && x.note.trim() ? x.note.trim() : kind === "question" ? UND_UNCLEAR : "";
      return { line: x.line.trim(), kind, label: UND_KIND[kind], note, setting,
        text: setting ? `${setting.label} → ${setting.valueLabel}` : "" };
    });
  }
  const undPath = (key) => key.split(".");
  // the form with exactly that setting in it ("להחיל"): a copy, the draft given is not changed; anything the page does
  // not know changes nothing. The person still presses "שמור"
  function applySetting(draft, setting) {
    const d = JSON.parse(JSON.stringify(draft));
    const s = undSetting(setting);
    if (!s) return d;
    const [a, b] = undPath(s.key);
    if (b) d[a] = { ...(d[a] || {}), [b]: s.value }; else d[a] = s.value;
    return d;
  }
  // the form already says it (the button is then not needed)
  const settingIn = (draft, setting) => {
    const s = undSetting(setting);
    if (!s || !draft) return false;
    const [a, b] = undPath(s.key);
    return (b ? (draft[a] || {})[b] : draft[a]) === s.value;
  };

  // what the page finds when it reads the settings again before a save: "" nobody saved since `base` was read, "mine"
  // a newer save under my name (another tab, or a save whose answer was lost), "theirs" someone else's (or no name)
  function csConflict(base, now, me) {
    const b = base || {}, n = now || {};
    if ((n.at || null) === (b.at || null) && (n.by || null) === (b.by || null)) return "";
    return me && n.by === me ? "mine" : "theirs";
  }

  // a time as course_settings writes "at": local, to the second, with its offset ("2026-12-21T09:05:07+02:00")
  const pad2 = (n) => String(n).padStart(2, "0");
  function localIso(d) {
    const off = -d.getTimezoneOffset(), a = Math.abs(off);
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`
      + `${off >= 0 ? "+" : "-"}${pad2(Math.floor(a / 60))}:${pad2(a % 60)}`;
  }

  // ---------- the grading page ----------
  // The course settings in one line, as the grading reads them (grading/course_rules.text): a value it doesn't know
  // counts as its default (an unknown level is normal, an `ignore` not exactly true is off, a rule needs a non-blank text)
  const LEVEL_NAME = { lenient: "מקלה", normal: "רגילה", strict: "מחמירה" };
  const IGNORE_NAME = [["calc", "טעויות חישוב"], ["copy", "טעויות בהעתקת השאלה"]];
  const nonBlank = (t) => typeof t === "string" && t.trim() !== "";
  function settingsLine(s) {
    s = s && typeof s === "object" ? s : {};
    const ig = s.ignore && typeof s.ignore === "object" ? s.ignore : {};
    const ignored = IGNORE_NAME.filter(([k]) => ig[k] === true).map(([, t]) => t);
    const rules = Array.isArray(s.learned) ? s.learned.filter((x) => x && typeof x === "object" && nonBlank(x.text)).length : 0;
    return [
      `רמה ${LEVEL_NAME[typeof s.level === "string" && Object.prototype.hasOwnProperty.call(LEVEL_NAME, s.level) ? s.level : "normal"]}`,
      ignored.length ? `מתעלמים מ${ignored.join(" ומ")}` : "",
      rules ? (rules === 1 ? "כלל אחד" : `${rules} כללים`) : "",
      s.free && typeof s.free === "object" && nonBlank(s.free.text) ? "הגדרות במילים שלך" : "",
    ].filter(Boolean).join(" · ");
  }

  // The team's split of the grading (website/app.js info()): what waits for grading, what of it is mine, what is free,
  // who holds the rest. `grading`: works this computer grades right now
  function gradeInfo(a, me) {
    const subs = subsOf(a), toGrade = subs.filter((s) => s.status === "pulled");
    const people = new Map();
    subs.forEach((s) => {
      if (!s.claim) return;
      const p = people.get(s.claim.who) || { who: s.claim.who, all: 0, left: 0 };
      p.all++;
      if (s.status === "pulled") p.left++;
      people.set(s.claim.who, p);
    });
    const myLeft = toGrade.filter((s) => !!me && !!s.claim && s.claim.who === me).map((s) => s.id);
    const free = toGrade.filter((s) => !s.claim).length;
    return {
      toGrade: toGrade.length, myLeft, free, canTake: myLeft.length + free,
      heldByOthers: toGrade.length - myLeft.length - free,
      grading: subs.filter((s) => s.status === "grading").length,
      mine: people.get(me) || { who: me, all: 0, left: 0 },
      others: [...people.values()].filter((p) => p.who !== me).sort((x, y) => y.all - x.all),
    };
  }
  // "בדוק" without Claude (website/app.js stageButton: "צריך מפתח Claude"): only when the check on this computer finished
  // and said no. While it still checks (or health was not asked yet) the server decides, and says what is missing.
  // The state is read once and says "no" while the system that just started still checks; health is asked again until it
  // knows, so a "yes" of either one counts
  const claudeVia = (state, health) => (health && health.claudeVia) || (state && state.claudeVia) || null;
  const gradeOff = (state, health) => !!state && state.claude === false && !!health && health.checking === false && !health.claude;
  // what the server answers then (grading/grade.py NO_KEY), shown on the page as it is, with its lines
  const GRADE_NO_KEY = "אין חיבור ל-Claude, ולכן אי אפשר לבדוק. אחת משתי הדרכים:\n"
    + "1. Claude Code מחובר במחשב (כמו להעלאה למודל): מריצים פעם אחת claude auth login.\n"
    + "2. מפתח API: מוסיפים לקובץ .env שבתיקיית הריפו שורה כזו:\n"
    + "    ANTHROPIC_API_KEY=...\n"
    + "ומפעילים מחדש את start.bat (ב-Mac: start.sh).";
  // the works "בדוק N" sends: my works not graded yet, then free ones picked at random (as the server's claims "next"
  // picks them, dashboard/actions.change_claims). Nothing is claimed here: the run claims what it grades
  // (grading/grade.py: a work someone else took in the meantime stays theirs), so a run the server refuses claims nothing
  function gradeIds(a, me, n, rand = Math.random) {
    const I = gradeInfo(a, me), want = gradeCount(n, I.canTake);
    const free = subsOf(a).filter((s) => s.status === "pulled" && !s.claim).map((s) => s.id);
    const picked = [];
    while (free.length && I.myLeft.length + picked.length < want) picked.push(free.splice(Math.floor(rand() * free.length), 1)[0]);
    return [...I.myLeft, ...picked.sort()].slice(0, want);
  }
  // how many to grade now: what was asked, from 1 to what I can take; and the chips (website/app.js gradePickHTML)
  const gradeCount = (want, canTake) => Math.max(1, Math.min(Number(want) || 1, canTake));
  const gradeChips = (max) => [...new Set([25, 50, 100, max].filter((c) => c >= 1 && c <= max))];

  // The body of POST api/grade, the one the current site sends (website/app.js runLocalGrade): the model, the parallel
  // runs, the official solution and the grading instructions as saved on this computer by the current site
  // (localStorage "ac:claude", "ac:instr.grade": the same origin), with its defaults when nothing was saved
  const GRADE_INSTR = [
    "לבדוק כל שאלה בנפרד, לפי המחוון ולפי הפתרון הרשמי.",
    "פתרון נכון בדרך אחרת מקבל ניקוד מלא.",
    "טענה בלי הוכחה או נימוק לא מקבלת ניקוד.",
    "לסמן על גבי העבודה את המקום המדויק של כל טעות, ולכתוב לידו הערה קצרה.",
    "אם כתב היד לא קריא או שהביטחון בציון נמוך, לסמן את העבודה לבדיקה ידנית.",
    "משוב בעברית, ענייני ומעודד. לפתוח במה שנעשה טוב.",
  ].join("\n");
  const GRADE_CLAUDE = { model: "claude-opus-5-5", parallel: 5, sendSolution: true };
  function gradeBody(a, ids, saved) {
    const c = (saved && saved.claude) || GRADE_CLAUDE, instr = saved && saved.instr != null ? saved.instr : GRADE_INSTR;
    return { course: a.courseFolder, assignment: a.folder, ids,
      model: c.model, parallel: c.parallel, sendSolution: c.sendSolution, instructions: instr };
  }

  // "לבדוק שוב עם Claude" (POST api/new/regrade): a graded or failed work that is not approved and not being graded now. A work
  // another grader holds only when it waits for a person (the server's queue: needs review or failed), as the server decides
  // (dashboard/new_api.py _regrade: the others stay theirs, and the new grade is written in my file)
  function regradable(sub, me) {
    if (!sub || sub.approved || sub.status === "grading" || !(sub.score != null || !!sub.failed)) return false;
    return !sub.claim || sub.claim.who === me || hasKind(sub);
  }
  const regradeBody = gradeBody;

  // a grading run as GET api/grade gives it, and the line at its end (website/app.js followGrade)
  function gradeProgress(job) {
    const done = Object.keys((job && job.done) || {}).length, total = Number(job && job.total) || 0;
    return { done, total, pct: total ? Math.round((100 * Math.min(done, total)) / total) : 0,
      text: job && job.stopping ? `עוצר… (נבדקו ${done})` : `נבדקו ${done} מתוך ${total}…` };
  }
  // the time left by the pace so far; the first works end together (several run at once), so not before 5 of them did
  function gradeLeft(job, now) {
    const { done, total } = gradeProgress(job), ms = now - new Date((job && job.started_at) || NaN).getTime();
    if (!job || job.stopping || done < 5 || done >= total || !(ms > 0)) return "";
    return etaText((ms / 1000 / done) * (total - done));
  }
  function gradeEnd(job) {
    const r = (job && job.report) || {};
    const failed = Object.keys(r.failed || {}).length, stopped = (r.stopped || []).length;
    return { text: job.error || `${stopped ? "הבדיקה נעצרה" : "הבדיקה הסתיימה"}: ${job.summary}`, warn: !!(job.error || failed || stopped) };
  }

  // ---------- the pull page (website/app.js startPullFlow, runLocalPull, pullPhase, pullView) ----------
  // "https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=3438636&action=grading" or "3438636" → "3438636"
  const parseMoodleId = (text) => ((text || "").match(/[?&]id=(\d+)/) || (text || "").trim().match(/^(\d+)$/) || [])[1] || null;
  // POST api/pull: {script} asks for the script and the page, {byScript} waits for the parts in Downloads and takes them
  const pullBody = (a, { moodleId, full, limit, script, byScript } = {}) => ({
    course: a.courseFolder, assignment: a.folder, ...(script && { script: true }), ...(moodleId && { moodleId }),
    ...(full && { full: true }), ...(!full && limit > 0 && { limit }), ...(byScript && { byScript: true }),
  });
  // between two direction marks (LRI…PDI), so "600 MB" and "40%" don't flip inside a Hebrew sentence
  const iso = (t) => `\u2066${t}\u2069`;
  const size = (b) => iso(b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : `${Math.round(b / 1e6)} MB`);
  const LONG_WAIT = "לא סוגרים את כרום ולא מכבים את המחשב. ZIP גדול ממודל יכול לקחת כמה דקות.";
  const HERE = "מכאן הכול קורה במחשב הזה, בלי מודל. אפשר לעבור לחלון אחר.";
  // what the server says the pull is doing (GET api/pull, dashboard/actions.py PullProgress) → a step of four, the words,
  // and percent: the download 0-60, checking the ZIP 60-70, extracting 70-90, numbering 90-100
  function pullPhase(p) {
    p = p || {};
    const f = p.total ? Math.min(p.done / p.total, 1) : 0, pct = iso(`${Math.round(100 * f)}%`);
    switch (p.phase) {
      case "paste": return { step: 0, pct: null, short: "מחכה להדבקה במודל…", text: "מחכה שתדביקו את הסקריפט בעמוד ההגשות במודל", hint: "ההורדה מתחילה ברגע שמדביקים, והחלקים נספרים כאן לבד. אחרי 10 דקות בלי הדבקה ההמתנה נגמרת." };
      case "connect": return { step: 0, pct: null, short: "בודק חיבור למודל…", text: "בודק שהתוסף של Claude בכרום מחובר ושכרום מחובר למודל (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "claude": return { step: 0, pct: null, short: "Claude פותח את מודל…", text: "Claude פותח את מודל בכרום ומכין את ההורדה (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "download": return {
        step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
        text: p.total ? `מוריד ממודל: ${size(p.done)} מתוך כ-${size(p.total)}` : `מוריד ממודל: ${size(p.done)} עד עכשיו`,
        hint: p.total ? LONG_WAIT : `${LONG_WAIT} זו ההורדה הראשונה של המטלה, אז עוד לא ידוע כמה גדול ה-ZIP.`,
      };
      case "parts": return {
        step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
        text: p.total ? `מוריד ממודל בחלקים: ${p.done} מתוך ${p.total} חלקים הגיעו` : `מוריד ממודל בחלקים: ${p.done} חלקים הגיעו עד עכשיו`,
        hint: LONG_WAIT,
      };
      case "check": return { step: 1, pct: Math.round(60 + 10 * f), short: "בודק את ה-ZIP…", text: `בודק שה-ZIP שלם: ${pct}`, hint: HERE };
      case "extract": return { step: 2, pct: Math.round(70 + 20 * f), short: "מחלץ…", text: `מחלץ את ה-ZIP: ${pct}`, hint: HERE };
      case "worksheet": return { step: 3, pct: 99, short: "מוריד את גיליון הציונים…", text: "מוריד ממודל את גיליון הציונים (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "number": return { step: 3, pct: Math.round(90 + 10 * f), short: "ממספר הגשות…", text: `ממספר הגשות: ${p.done} מתוך ${p.total}`, hint: HERE };
      default: return { step: 0, pct: 1, short: "מתחיל…", text: "מתחיל משיכה ממודל…", hint: LONG_WAIT };
    }
  }
  // with the time left (eta_s: the server's guess from the phase's pace so far); after the download, about a minute here
  const etaText = (sec) => (sec == null ? "" : sec < 50 ? "נשארה פחות מדקה" : `נשארו בערך ${Math.round(sec / 60)} דקות`);
  function pullProgress(p) {
    const v = pullPhase(p), eta = etaText(p && p.eta_s);
    if (!eta) return v;
    return { ...v, text: `${v.text} · ${eta}${v.step === 0 ? " להורדה, ואחריה עוד כדקה במחשב" : ""}` };
  }
  // the pulls in the assignment's log (dashboard/actions.py _activity: one line per row of Pull log.csv), newest first
  const pullsOf = (a) => ((a && a.log) || []).filter((l) => l.kind === "pull").sort((x, y) => String(y.at || "").localeCompare(String(x.at || "")));

  // ---------- the return (website/app.js sendPanelHTML, startLocalSend, followSend) ----------
  // The system uploads every marked work that is new or changed since its last upload (moodle/send.prepare_batch): a
  // part of them ("רק מה שעברתי", "רק מה שסימנתי") waits for a decision about Moodle, and nothing is prepared for it
  const uploadScopeOk = (scope) => scope === "all";
  const numList = (items, max = 20) => (items.length > max ? `${items.slice(0, max).join(", ")} ועוד ${items.length - max}` : items.join(", "));
  function batchNotes(b) {
    const out = [];
    if (b && b.not_approved && b.not_approved.length) out.push(`לידיעה: ${b.not_approved.length} מהן עוד לא סומנו כמאושרות בקובצי הציונים.`);
    if (b && b.too_big && b.too_big.length) out.push(`גדולות מדי ולא ייכללו: ${numList(b.too_big)}`);
    if (b && b.resubmitted && b.resubmitted.length) out.push(`הוגשו מחדש אחרי הבדיקה ולא ייכללו: ${numList(b.resubmitted)}`);
    return out;
  }
  // GET api/upload is the one upload of this computer: is it this assignment's
  const sendFor = (job, a) => !!(job && a && job.course === a.courseFolder && job.assignment === a.folder);
  const sendText = (job) => (job.phase === "verify" ? "קורא ממודל מה יש אצל כל סטודנט…" : job.phase === "grades" ? "מעלה את הציונים למודל…" : `מעלה קובץ ${Math.min((job.done || 0) + 1, job.total || 1)} מתוך ${job.total}…`);
  const sendPct = (job) => (job && job.total ? Math.round((100 * (job.done || 0)) / job.total) : 0);
  // a stop that "המשך" may resume. "mismatch" (Moodle imported, the numbers are off) and "stale" are not: a person
  // checks Moodle and prepares again, so nothing is imported twice by one click (tests/moodle/test_send_run.py)
  const RESUMABLE = ["needs_login", "user", "error"];
  // "המשך" on a stopped upload (website/app.js startLocalSend(batch_id)): the same batch. A dry run goes on as a dry run,
  // so "המשך" never turns it into a real upload: that takes the confirm panel's own "כן, להעלות". null: no "המשך"
  // ---------- the upload script asks through this tab (website/app.js, the "message" listener; PR #199) ----------
  // Moodle's page may not connect to this computer (its Content-Security-Policy), so the script pasted there asks the
  // tab that opened Moodle, by postMessage. Answered only for Moodle's page (moodleOrigin from /api/health) and only the
  // four addresses of the script upload; the server still checks the run's token in the question.
  const MOODLE_ORIGIN = "https://moodle.bgu.ac.il";
  const RELAY_PATH = /^(next|zip|result|worksheet)\?[\w%.=&~+()-]*$/;
  // a message: what to ask the system ({id, path, post, body}), or null when it is not answered at all
  function relayAsk(data, origin, moodleOrigin, hasSource) {
    const d = data;
    if (!d || typeof d.bodekAsk !== "number" || typeof d.path !== "string" || !hasSource) return null;
    if (origin !== (moodleOrigin || MOODLE_ORIGIN)) return null;
    if (!RELAY_PATH.test(d.path)) return null;
    const post = d.method === "POST";
    return { id: d.bodekAsk, path: d.path, post, body: post ? d.body : undefined };
  }
  // grades only (website/app.js prepareLocalSend / prepareLocalGrades): every marked work is already in Moodle and
  // only grades wait. The confirm panel's line, as the current site words it
  const gradesOnlyText = (n) => `כל העבודות הבדוקות כבר במודל. ${n} ציונים יעלו עכשיו.`;
  const gradesOnly = (batch) => (!!batch && !((batch.zips || []).length) && Number(batch.grades) > 0 ? Number(batch.grades) : 0);

  const sendResume = (job) => (job && job.batch_id && RESUMABLE.includes(job.stopped)
    ? { batchId: job.batch_id, dryRun: !!job.dry_run, label: job.dry_run ? "המשך הבדיקה היבשה" : "המשך" } : null);

  // One run of an assignment at a time (website/app.js stageButton: state.run[A.id] disables every stage's button):
  // why `stage` waits, when another stage of the same assignment runs on this computer. running: {pull, grade, upload}
  const RUN_NAME = { pull: "משיכה", grade: "בדיקה", upload: "העלאה למודל" };
  function runBlock(stage, running) {
    const other = Object.keys(RUN_NAME).find((k) => k !== stage && running && running[k]);
    return other ? `רצה עכשיו ${RUN_NAME[other]} של המטלה הזו. אפשר להמשיך כשהיא תסתיים.` : "";
  }
  // the return of an assignment that someone else on the team took (website/app.js ownerOf, stageButton): its button
  // is theirs until it is taken over ("העבר אליי"). The pull stays open to everyone
  const returnOwner = (a, me) => { const o = a && a.owners && a.owners.return; return o && o.who && o.who !== me ? o : null; };
  // the pull of an assignment that someone else on the team took: shown with "העבר אליי"; mine or nobody's: null
  const pullOwner = (a, me) => { const o = a && a.owners && a.owners.pull; return o && o.who && o.who !== me ? o : null; };
  // the check against Moodle read only a part of the students (a filter left on in Moodle's table): the server's line says
  // "הציגה רק N מתוך M". Not a pass: the person clears the filter and runs it again.
  // Its source is the text of moodle_verify.summary (pinned by tests/new_ui/test_verify_advice.py). Follow-up once
  // dashboard/actions.py may change: _verify_after puts moodle_rows / worksheet_rows into job.verify, and this reads them
  function verifyAdvice(job) {
    const m = job && job.phase === "verify" && /הציגה רק (\d+) מתוך (\d+)/.exec(job.message || "");
    return m ? `הטבלה במודל הציגה רק ${m[1]} מתוך ${m[2]} סטודנטים, ולכן זו לא בדיקה מלאה. מנקים את הסינון בטבלת ההגשות במודל ומריצים את הבדיקה שוב.` : "";
  }
  // the manual pull's command (CLAUDE.md): an empty slot's first ingest also names its folders
  const pullManualCmd = (a) => `python -m moodle ingest ${a.moodleId || "<מזהה>"}${a.empty ? ` --course "${a.courseFolder}" --name "${a.folder}"` : ""}`;

  // ---------- what the person signed in may do (website/auth.js BodekAuth.me(), dashboard/permissions.py me) ----------
  // Only so that nobody clicks a button the server will refuse, as website/access.js hides the current site's: the
  // server is the gate (dashboard/permissions.py), and its refusal is shown when it comes anyway. me: {role, can: [...]}
  // of the person signed in; null on a system with no permissions list: everything, as before.
  // Each thing on the screen → the action it needs (moodle/access.py EDITOR_CAN), and what it says when it is not theirs
  const ASK_FOR_IT = "אפשר לבקש אותה מהאדמין או ממנהל הקורס.";
  const MAY = {
    pull: ["pull", "אין לך הרשאה למשוך הגשות."],
    grade: ["grade", "אין לך הרשאה להריץ בדיקה או לקחת עבודות."],
    upload: ["return", "אין לך הרשאה להעלות למודל."],
    key: ["rubric", "אין לך הרשאה לשנות את המכוון של המרצה."],
    settings: ["rubric", "אין לך הרשאה לשמור את הגדרות הקורס."],
    review: ["review", "אין לך הרשאה לשנות ציונים והערות או לסמן \"עברתי\"."],
    reports: ["reports", "אין לך הרשאה להפיק דוח."],
    // the integrity fix (POST api/integrity/fix, ADMIN on the server): no action of the list gives it, only the admin role
    // and "הוספה" (POST api/course, ADMIN on the server too): a year, a course or assignments
    material: ["rubric", "אין לך הרשאה לשנות את פרטי המטלה או את החומרים שלה."],
    build: ["rubric", "אין לך הרשאה לבנות מחוון."],
    admin: [null, "רק האדמין יכול לעשות את זה: לתקן את שלמות הנתונים, או לפתוח שנה, קורס ומטלות."],
  };
  // what a viewer may see (moodle/access.allows "sees:<what>", website/access.js sees): no list (me null) and the admin
  // see all; nobody sees outside their courses; then /api/auth's `sees`, which the server already worked out by role
  // (a manager or an editor sees everything in their courses, a viewer "progress" plus what the admin opened)
  function sees(me, what, course) {
    if (!me || me.role === "admin") return true;
    // the list holds course NAMES, valid in every semester; a course here is its id or its name (access.allows)
    if (course != null && Array.isArray(me.courses) && !me.courses.includes(courseName(course))) return false;
    if (!Array.isArray(me.sees)) return me.role === "manager" || me.role === "editor" || what === "progress";
    return me.sees.includes(what);
  }
  // the review page of a person who does not see the works and grades of the course: this one line, and no call for them
  const NO_WORKS = `אין לך הרשאה לראות את העבודות והציונים בקורס הזה, אז אין כאן מה לסקור. ${ASK_FOR_IT}`;
  // "" when `thing` is theirs, else the one line that says why not
  function denied(me, thing) {
    const m = MAY[thing];
    if (!me || !m || me.role === "admin") return "";
    if (m[0] === null) return m[1];  // the admin's alone: there is nobody to ask for it but the admin
    if (Array.isArray(me.can) && me.can.includes(m[0])) return "";
    return `${m[1]} ${ASK_FOR_IT}`;
  }
  // true when there is no permissions list on the system (me null) or the person is the admin (the integrity fix is theirs)
  const admin = (me) => !me || me.role === "admin";

  // ---------- "סנכרון" (POST api/refresh): what changed per assignment since the state we held, and OneDrive's word ----------
  // the wording of website/app.js stageCounts / syncChanges / oneDriveNotes (the current site's files cannot change)
  function stageCounts(state) {
    const out = {};
    ((state && state.assignments) || []).filter((a) => !a.empty).forEach((a) => {
      const c = countsOf(a);
      out[`${a.courseFolder}/${a.folder}`] = { a, pulled: c.pulled, graded: c.graded, returned: c.returned };
    });
    return out;
  }
  const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
  // [{warn, text}]: what api/refresh's `onedrive` says about OneDrive on this computer (dashboard/onedrive_check.py status)
  function oneDriveNotes(od) {
    if (!od) return [];
    const out = [];
    if (od.synced === false) out.push({ warn: true, text: "התיקייה במחשב הזה היא עותק מקומי ולא תיקייה של OneDrive: מה שאחרים בצוות עושים לא מגיע אליה לבד." });
    if (od.signin) out.push({ warn: true, text: "OneDrive לא מצליח להתחבר לאוניברסיטה (צריך אימות דו-שלבי), ולכן לא מביא את מה שהשתנה בענן. מפעילים את הקיצור \"חיבור OneDrive BGU\" בשולחן העבודה, מתחברים ומאשרים בטלפון, ולוחצים שוב על סנכרון." });
    if (od.started) out.push({ warn: true, text: "OneDrive לא רץ במחשב, אז הפעלתי אותו. עד שיביא את מה שהשתנה בענן יכולות לעבור כמה דקות: כדאי ללחוץ שוב על סנכרון בעוד דקה." });
    else if (od.running === false) out.push({ warn: true, text: "OneDrive לא רץ במחשב ולא הצלחתי להפעיל אותו. מפעילים אותו מתפריט התחל ולוחצים שוב על סנכרון." });
    if (od.pending) out.push({ warn: true, text: `${plural(od.pending, "קובץ אחד מהמחשב הזה עוד לא עלה", "קבצים מהמחשב הזה עוד לא עלו")} ל-OneDrive (למשל ${(od.pendingFiles && od.pendingFiles[0]) || ""}). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.` });
    if (!out.length && od.synced) out.push({ warn: false, text: "האפליקציה של OneDrive רצה ומחוברת, וכל הקבצים של המחשב הזה כבר בענן." });
    return out;
  }
  const syncWarn = (rep) => oneDriveNotes(rep && rep.onedrive).some((n) => n.warn);
  // prev: the state held before the sync (null: none, so nothing to compare), next: the state it brought, rep: the answer
  // of api/refresh. One line per assignment that changed, then one line from OneDrive (never none: "not known" says so)
  function syncLines(prev, next, rep) {
    const what = [["pulled", "נמשכו"], ["graded", "נבדקו"], ["returned", "הוחזרו"]];
    const before = prev ? stageCounts(prev) : null;
    const changes = !before ? [] : Object.entries(stageCounts(next)).flatMap(([k, n]) => {
      const o = before[k] || { pulled: 0, graded: 0, returned: 0 };
      const parts = what.filter(([f]) => n[f] !== o[f]).map(([f, w]) => `${w} ${n[f]} (קודם ${o[f]})`);
      return parts.length ? [`${n.a.title}, ${n.a.course}: ${parts.join(", ")}`] : [];
    });
    const notes = oneDriveNotes(rep && rep.onedrive);
    return [...changes, notes.length ? notes.map((n) => n.text).join(" ") : "מצב OneDrive במחשב הזה לא ידוע."];
  }
  // ---------- the integrity banner (GET api/integrity: one datastore.doctor report per assignment) ----------
  // read as integrityBannerHTML of website/app.js reads it: the report of this assignment, without its "info" lines
  const INTEGRITY_LEVEL = { reject: "שגיאה", warn: "אזהרה", info: "ידיעה" };
  function integrityOf(list, a) {
    const r = a && Array.isArray(list) ? list.find((x) => x.course === a.courseFolder && x.folder === a.folder) : null;
    const problems = r ? (r.problems || []).filter((p) => p.level !== "info") : [];
    if (!problems.length) return { problems: [], text: "", fixable: 0, checkedAt: r ? r.checked_at || "" : "" };
    const s = r.summary || {};
    const text = `שלמות הנתונים: ${s.reject ? `${s.reject} שגיאות` : ""}${s.reject && s.warn ? ", " : ""}${s.warn ? `${s.warn} אזהרות` : ""}`;
    return { problems, text, reject: s.reject || 0, fixable: (r.fixable || []).length, checkedAt: r.checked_at || "" };
  }
  // ---------- the copying check (copying/check.py, GET/POST api/copying): a button, never automatic ----------
  // the words of copying/check.py KIND_TEXT, same keys in the same order (a test compares them)
  const COPY_KIND = {
    file: "אותו קובץ בדיוק",
    doc_id: "אותו מזהה מסמך פנימי (נוצרו מאותו מסמך)",
    author: "אותו מחבר במטא-דאטה של ה-PDF",
    created: "אותו רגע יצירה במטא-דאטה של ה-PDF",
    page: "עמוד זהה (אותה סריקה או תמונה)",
    text: "עמוד עם כמעט אותו טקסט",
  };
  // What the copying panel shows: a = the assignment ({copying, coursePolicy, courseFolder, folder}), job = GET api/copying
  // ({running, done, total, course, assignment}). state: "running" (the job is this assignment's), "never" (no report),
  // "stale" (files came or changed since it ran), else "done". warnPolicy: in a course whose Moodle grade is by what was
  // handed in (identical work = 0), a check that never ran or is behind means no work is zeroed for copying (plan ruling H1)
  function copyingView(a, job) {
    const rep = (a && a.copying) || null, policy = !!(a && a.coursePolicy);
    const mine = !!(job && job.running && job.course === a.courseFolder && job.assignment === a.folder);
    const behind = !rep || !!rep.stale;
    const state = mine ? "running" : !rep ? "never" : rep.stale ? "stale" : "done";
    const text = state === "running" ? `נבדקו ${job.done || 0} מתוך ${job.total || 0}…`
      : state === "never" ? "בדיקת ההעתקות עוד לא רצה במטלה הזו."
      : state === "stale" ? `הגיעו הגשות או שינויים מאז הבדיקה האחרונה: ${rep.summary || ""}` : (rep.summary || "");
    const pairs = ((rep && rep.pairs) || []).map((p) => ({
      a: p.a, b: p.b, strong: p.level === "strong",
      why: (p.reasons || []).map((r) => COPY_KIND[r.kind] || r.kind).join(", "),
    })).sort((x, y) => Number(y.strong) - Number(x.strong));  // stable: the server's order inside each level
    return { state, text, pairs, warnPolicy: policy && behind };
  }

  // ---------- the team's wording of the questions and solutions (report.reference, GET/POST api/reference) ----------
  // The three fields report/reference_edits.py keeps a team wording for (a test compares them with report.REFERENCE_FIELDS)
  const REF_FIELDS = ["question", "final", "solution"];
  const REF_TITLES = { question: "השאלה", final: "התשובה הסופית", solution: "הפתרון" };
  // one row per question of the rubric, in its order, with what api/reference answered for it (matched without spaces,
  // as a mark's part is: the server's label may have another spacing) or null when it answered nothing for it
  function refRows(a, questions) {
    const by = new Map();
    (Array.isArray(questions) ? questions : []).forEach((r) => { const k = normLabel(r && r.label); if (!by.has(k)) by.set(k, r); });
    return ((a && a.rubric) || []).map((q) => ({ label: q.label, ref: by.get(normLabel(q.label)) || null }));
  }
  // the server's wording is HTML-escaped text (the formulas stay between $...$): as plain text for a person and a textarea
  const htmlPlain = (h) => String(h ?? "").replace(/<br\s*\/?>|<\/p>/gi, "\n").replace(/<[^>]*>/g, "")
    .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&").trim();
  const plainList = (l, sep) => (Array.isArray(l) ? l : []).map(htmlPlain).filter(Boolean).join(sep);
  // one field of one question: {lecturer: the lecturer's wording, team: {text, by, at} | null, text: what is shown and what
  // the textarea opens with}. The lecturer's final answer is the sheet's boxed ones, or the rubric's answer when there is no sheet
  function refField(ref, field) {
    const r = ref || {}, team = (r.edits && r.edits[field]) || null;
    const lecturer = field === "question" ? htmlPlain(r.question)
      : field === "final" ? (plainList(r.final, "\n") || htmlPlain(r.answer))
      : (plainList(r.solutions, "\n\n") || htmlPlain(r.outline));
    return { lecturer, team, text: team ? team.text : lecturer };
  }

  // the buttons (data-act) of each thing: a page drawn with one of them disables it, with the line as its title
  const ACT_THING = {};
  for (const [thing, acts] of Object.entries({
    pull: ["pull-take", "pull-release", "pull-pick", "pull-go", "pull-full", "pull-script-go", "pull-script-copy", "pull-script-cancel"],
    grade: ["grade-pick", "grade-go", "grade-stop", "regrade-one", "regrade-queue", "regrade-queue-yes", "regrade-queue-no", "claim-next", "release-mine", "copying-go", "open-folder-assignment", "open-folder-inbox", "open-folder-upload", "ready-install", "ready-install-yes", "ready-login", "ready-login-again"],
    upload: ["upload-open", "send-prepare", "send-confirm", "send-dry", "send-resume", "send-stop", "send-script-go", "send-script-copy", "verify-go",
      "grades-flow", "grades-confirm"],
    key: ["key-save", "key-remove", "ref-edit", "ref-save", "ref-restore"],
    settings: ["cs-save", "cs-force", "free-understand", "free-apply"],
    material: ["details-save", "details-add-q", "details-del-q", "details-ack-yes", "details-ack-no", "details-reset",
      "material-sheet", "material-solution"],
    admin: ["integrity-fix", "integrity-fix-yes", "courses-edit", "course-edit-open", "course-edit-go"],
    // every action of the rubric screen whose route is can:rubric (dashboard/permissions.py); moving around the screen is not one
    build: ["rb-build", "rb-resume", "rb-stop", "rb-approve", "rb-approve-asis", "rb-calibrate", "rb-discard", "rb-import", "rb-open",
      "rb-publish", "rb-step", "tb-save", "tb-render", "dl-add", "dl-save", "dl-edit", "dl-remove", "imp-save", "rm-apply", "rm-del", "rm-round",
      "sm-run", "sm-stop", "tex-check", "tex-install"],
    reports: ["report-open"],
    review: ["place", "note-edit", "note-save", "note-del", "rv-handed", "rv-handed-save", "rv-handed-undo", "fb-save", "fg-save", "fg-zero", "fg-handed", "resave", "wk-done",
      "rm-add", "sm-remark", "rm-flush"],             // a remark on the rubric: POST api/new/rubric/remark is can:review, like a grade edit
  })) acts.forEach((a) => { ACT_THING[a] = thing; });
  const EDIT_ACTS = ["courses-edit", "course-edit-open", "course-edit-go"];   // their reason is the one of the design, not the general admin line
  // the readiness buttons (install Claude Code, sign in) are the grading page's, and also the rubric page's start panel: a person
  // who may build but not grade may press them there (the server lets any staff member: dashboard/permissions.py)
  const ALSO_THING = { "ready-install": "build", "ready-install-yes": "build", "ready-login": "build", "ready-login-again": "build" };
  const actDenied = (me, act) => {
    let why = ACT_THING[act] ? denied(me, ACT_THING[act]) : "";
    if (why && ALSO_THING[act] && !denied(me, ALSO_THING[act])) why = "";
    return why && EDIT_ACTS.includes(act) ? EDIT_NOT_ADMIN : why;
  };
  // this computer's Claude Code, from GET api/ready (actions.readiness): install first, then sign-in, then ready. A running
  // install or sign-in is busy (the panel asks again every READY_POLL_MS, and stops after READY_GIVE_UP_MS = LOGIN_MINUTES)
  const READY_POLL_MS = 3000, READY_GIVE_UP_MS = 600000;
  function readyStep(d) {
    const x = (step, text, busy = false) => ({ step, text, busy });
    if (!d) return x("unknown", "בודק אם Claude Code מותקן ומחובר במחשב הזה…");
    if (!d.installed) return d.installing ? x("installing", "מתקין את Claude Code… (כדקה)", true) : x("install", "Claude Code לא מותקן במחשב הזה.");
    if (!d.logged_in) {
      return d.login_running ? x("logging", "נפתח דף התחברות בדפדפן. אחרי ההתחברות זה יתעדכן לבד.", true)
        : x("login", "Claude Code מותקן, אבל לא מחובר לחשבון שלך.");
    }
    return x("ok", "Claude Code מחובר. אפשר לבדוק עבודות מהמחשב הזה.");
  }
  // who is signed in, in the sidebar (website/auth.js ROLES); with no permissions list, as before
  const ROLE_NAMES = { admin: "אדמין", manager: "מנהל קורס", editor: "בודק תרגילים", viewer: "צופה" };
  const roleName = (me) => (me ? ROLE_NAMES[me.role] || String(me.role || "") : "בודק/ת תרגילים");

  // the welcome line of the courses page for the person signed in: the first name of the permissions list, in a neutral
  // form (the current site has no gendered one); no permissions list: greeting(), as before
  const firstName = (name) => String(name || "").trim().split(/\s+/)[0] || "";
  const hello = (me, name) => (me ? (firstName(me.name) ? `שלום, ${firstName(me.name)}` : "שלום") : greeting(name));

  // ---------- the "הרשאות" page: website/access.js in /new's look, the same calls and bodies (GET/POST api/access,
  // POST api/courses). The server decides everything (dashboard/permissions.py, moodle/access.py); what it refuses,
  // does not happen. data: GET api/access {people, log, courses, roles, full}; me: BodekAuth.me() ----------
  // the page, in the menu, only for whom the server lets in (permissions.MANAGE): the admin, a course manager
  const accManages = (me) => !!me && (me.role === "admin" || me.manages === true);
  const ACC_OFFERED = ["editor", "manager", "admin"];  // "viewer" stays on the server, and the page does not offer it
  const ACC_ROLE_TEXT = {
    editor: "עובד בקורסים שלו: משיכה, מחוון, בדיקה, דוחות והחזרה. לא נותן הרשאות.",
    manager: "כמו בודק, וגם מוסיף ומסיר בודקים בקורסים שלו.",
    admin: "הכול, בכל הקורסים: קורס חדש, מנהלי קורס, והמסך הזה כולו.",
    viewer: "רק מסתכל. תפקיד ישן: אפשר להחליף אותו בלחיצה.",
  };
  const ACC_ACTIONS = { init: "הקמה", add: "נוסף", change: "שונה", remove: "הוסר", transfer: "האדמין הועבר", forget_account: "חשבון אופס", first_sign_in: "כניסה ראשונה" };
  const ACC_ORDER = { admin: 0, manager: 1, editor: 2, viewer: 3 };
  const accPeople = (data) => [...((data && data.people) || [])].sort((a, b) => ACC_ORDER[a.role] - ACC_ORDER[b.role]);
  // one person's card: what it shows and offers (access.js person). full: the admin's view; a course manager sees only
  // the graders of their courses, and a grader of every course ("fixed") only as it is
  function accCard(p, data, me) {
    const full = !!(data && data.full), mine = !!me && p.email === me.email, fixed = !full && !!p.allCourses;
    return {
      full, mine, fixed, all: !p.courses || !!p.allCourses, name: p.name || p.email.split("@")[0],
      rename: full || !p.elsewhere, roles: full, courses: p.role !== "admin" && !fixed,
      transfer: full && !mine && p.role !== "admin", forget: full && !!p.signedIn,
      out: fixed ? "" : !full && p.elsewhere ? "leave" : "remove",
    };
  }
  const toggled = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  // the bodies of POST api/access, as access.js sends them
  const accBody = {
    role: (email, role) => ({ action: "change", email, role }),
    courses: (email, courses) => ({ action: "change", email, courses }),
    rename: (email, name) => ({ action: "change", email, name }),
    remove: (email) => ({ action: "remove", email }),
    forget: (email) => ({ action: "forget", email }),
    transfer: (email) => ({ action: "transfer", email }),
    leave: (email) => ({ action: "change", email, courses: [] }),  // a course manager takes a grader off their own courses
  };
  // a click on a course chip of a card ("" = all courses): {body}, or {leave} (the last of a manager's courses of a
  // grader who has others), or {error}
  function accCourseClick(p, value, full) {
    const next = value === "" ? null : p.courses && !p.allCourses ? toggled(p.courses, value) : [value];
    if (next && !next.length) {
      if (!full && p.elsewhere) return { leave: true };
      return { error: full ? "צריך לפחות קורס אחד. כדי לתת את כולם לוחצים על \"כל הקורסים\"." : "זה הקורס האחרון שלו. כדי להוציא אותו לוחצים על \"הסר מהמערכת\"." };
    }
    return { body: accBody.courses(p.email, next) };
  }
  // what to ask before a role is changed, in order (access.js): each "no" stops it. [] when nothing changes: no asking
  function accRoleAsks(p, value, mine, name) {
    if (value === p.role) return null;
    const asks = [];
    if (value === "admin") asks.push(`להפוך את ${name} לאדמין? אדמין רואה ועושה הכול בכל הקורסים, ויכול לשנות הרשאות, גם את שלך.`);
    if (value === "manager" && !p.courses) asks.push(`${name} יהיה מנהל של כל הקורסים. אפשר לבחור לו קורסים מסוימים בכרטיס שלו. להמשיך?`);
    if (mine) asks.push("לשנות את התפקיד של עצמך? אחרי השינוי לא תוכל לחזור למסך הזה כאדמין, ורק אדמין אחר יוכל להחזיר אותך.");
    return asks;
  }
  const accAsk = {
    remove: (name) => `להסיר את ${name} מהמערכת? הכניסה שלו תיחסם מיד. אפשר להוסיף אותו שוב בכל רגע.`,
    forget: (name) => `לאפס את החשבון של ${name}? עושים את זה רק כשהכתובת עברה לחשבון Google אחר. הכניסה הבאה מהכתובת הזו תירשם כחשבון שלו.`,
    transfer: (name) => `להעביר את האדמין אל ${name}?\nאחרי ההעברה ${name} יהיה האדמין, ואתה תהיה בודק תרגילים. רק האדמין החדש יוכל להחזיר לך את התפקיד.`,
    leave: (name) => `להוריד את ${name} מהקורסים שלך? בקורס האחר שלו הוא נשאר.`,
  };
  // "הוסף" (access.js add): {body}, {error}, or null with no email typed
  function accAddBody(draft, data) {
    const full = !!data.full, cs = data.courses || [];
    if (!String(draft.email || "").trim()) return null;
    const body = { action: "add", email: draft.email.trim(), name: String(draft.name || "").trim(), role: full ? draft.role : "editor" };
    if (body.role !== "admin") {
      const picked = cs.filter((c) => (draft.courses || []).includes(c));
      if (picked.length) body.courses = picked;
      else if (!full) {
        if (cs.length !== 1) return { error: "צריך לבחור לפחות קורס אחד." };
        body.courses = cs;
      }
    }
    return { body };
  }
  // "צור קורס" (access.js addCourse): POST api/courses
  // period: the year and semester being viewed, {year, semester}: the course opens there (POST api/courses takes both)
  function accCourseBody(c, period) {
    const body = { name: String(c.name || "").trim(), title: String(c.title || "").trim() };
    if (period && period.year && period.semester) { body.year = period.year; body.semester = period.semester; }
    if (String(c.manager || "").trim()) body.manager = c.manager.trim();
    return body;
  }

  // ---------- "הוספה": a year, a course, assignments (website/app.js openAddDialog; GET api/course/options, POST api/course) ----------
  // The form is strings, as the fields give them: {year, semester, course ("" | "__new" | an existing name), name, title,
  // count, start ("0" | "1" | null)}. `opts` is what GET api/course/options says (moodle/new_folders.options)
  const addInit = (opts, here) => ({
    year: here && (opts.years || []).includes(here.year) ? here.year : opts.nextYear,
    semester: (here && here.semester) || "A",
    course: "", name: "", title: "", count: "", start: null,
  });
  // read + refresh of the current site's dialog: how many assignments the course has in the period (null: none yet), the
  // counts that may be chosen (an existing course only grows: from what it has), whether it can be sent, the line saying what is made
  function addCheck(opts, form) {
    const isNew = form.course === "__new";
    const known = (opts.courses || []).find((c) => c.name === form.course);
    const have = known ? (known.counts || {})[`${form.year}/${form.semester}`] ?? null : null;
    const count = Number(form.count) || 0;
    const max = opts.maxAssignments || 15;
    const counts = Array.from({ length: max }, (_, i) => i + 1).filter((n) => n >= (have ?? 1));
    const name = isNew ? String(form.name || "").trim() : form.course;
    const s = form.start == null || form.start === "" ? null : form.start;
    const parts = [];
    if (!(opts.years || []).includes(form.year)) parts.push(`שנה חדשה ${form.year} עם שלושת הסמסטרים`);
    parts.push(((opts.semesters || []).find((x) => x.id === form.semester) || {}).title || "");
    parts.push(name || "…");
    let ok = !!form.course && (!isNew || (name && String(form.title || "").trim())) && count > 0;
    if (have !== null) {
      ok = ok && count > have;
      parts.push(count > have ? `יתווספו ${count - have} מטלות` : "אין מה להוסיף");
    } else if (form.course) {
      ok = ok && s !== null;
      parts.push(count ? (s !== null ? `Assignment ${s}${count > 1 ? `–${Number(s) + count - 1}` : ""}` : `${count} מטלות`) : "…");
    }
    return { ok: !!ok, have, counts, preview: form.course ? `ייווצרו: ${parts.join(" › ")}` : "" };
  }
  // refresh's rebuilding of the count list: when what the course has in the period changed (its first possible count or
  // its `have`), the count is what the course has, or the old one if it is still among the counts, else none
  function addSettle(opts, prev, next) {
    const a = addCheck(opts, prev), b = addCheck(opts, next);
    if (a.counts[0] === b.counts[0] && a.have === b.have) return next;
    const keep = b.counts.includes(Number(next.count)) ? String(next.count) : "";
    return { ...next, count: b.have !== null ? String(b.have) : keep };
  }
  // the body of POST api/course: start only for a course that is new in that period
  function addBody(opts, form) {
    const isNew = form.course === "__new", have = addCheck(opts, form).have;
    const s = form.start == null || form.start === "" ? null : form.start;
    return { year: form.year, semester: form.semester, name: isNew ? String(form.name).trim() : form.course,
      title: isNew ? String(form.title).trim() : "", count: Number(form.count) || 0, ...(s !== null && have === null && { start: Number(s) }) };
  }
  // the change handler of the current site: a new course whose name (English, any case) or Hebrew name is one that exists
  // is that course (its other name comes from it). The same object when nothing matches
  function addResolve(opts, form) {
    const n = String(form.name || "").trim().toLowerCase(), t = String(form.title || "").trim();
    const cs = opts.courses || [];
    const known = (n && cs.find((c) => c.name.toLowerCase() === n)) || (t && cs.find((c) => c.title && c.title === t));
    return known ? { ...form, course: known.name, name: "", title: "" } : form;
  }
  // after POST api/course: the pickers go to the course, at the first assignment that was just made
  function addLanding(state, sel, res) {
    const c = coursesOf(state || {}).find((x) => x.folder === res.course);
    if (!c) return sel;
    const first = c.assignments.find((a) => (res.created || []).includes(a.folder)) || c.assignments[0] || null;
    return { ...sel, year: c.year, semester: c.semester, courseId: c.id, assignmentId: first ? first.id : null, picking: !first };
  }
  const addToast = (res) => (res.createdCourse ? `הקורס נפתח, עם ${res.count} מטלות` : `נוספו ${(res.created || []).length} מטלות`);
  // ---------- "עריכת קורסים": a course in chosen years and semesters, assignments that only grow (Matan, 2026-12-23) ----------
  // The window of "הוספה" grown into a grid: a cell per year × semester, each ticked cell is one POST api/course in the shape
  // addBody gives for one period. form: {course ("" | "__new" | a name), title, name, cells: {"<year>/<sem>": true},
  // count (all ticked cells), over: {"<year>/<sem>": n} (one cell's own count), start ("0" | "1" | null)}
  const EDIT_NOT_ADMIN = "רק אדמין פותח קורסים ומטלות.";
  const editInit = (opts, here, courseName) => ({
    course: courseName || "", title: "", name: "",
    cells: courseName && here && here.year && here.semester ? { [`${here.year}/${here.semester}`]: true } : {},
    count: "", over: {}, start: null,
  });
  // every year that exists, oldest first, then the next one (new), once
  function editRows(opts) {
    const years = [...new Set(opts.years || [])].sort();
    const rows = years.map((year) => ({ year, isNew: false }));
    if (opts.nextYear && !years.includes(opts.nextYear)) rows.push({ year: opts.nextYear, isNew: true });
    return rows;
  }
  // the highest assignment number a course has in a period, from the state; null when the state does not hold the course there
  function highestNumber(state, key, name) {
    const c = state && coursesOf(state).find((x) => x.folder === `${key}/${name}`);
    const nums = c ? c.assignments.map(slotOf).filter((n) => n !== null) : [];
    return nums.length ? Math.max(...nums) : null;
  }
  // what is ticked, what each cell would make, and every refusal (the server checks again): {ok, errs, lines}
  // state: GET /api/state, which holds the assignment numbers (options only has counts): the server numbers a grown course on
  // from its highest number + 1 (moodle/new_folders.add_course), so the label uses that; unknown there: no numbers in the label
  function editCheck(opts, form0, state) {
    const form = addResolve(opts, form0);           // a new course typed with a name that exists is that course
    const isNew = form.course === "__new";
    const known = (opts.courses || []).find((c) => c.name === form.course);
    const rows = editRows(opts), max = opts.maxAssignments || 15, errs = [], lines = [];
    const name = isNew ? String(form.name || "").trim() : form.course;
    if (!form.course) errs.push("צריך לבחור קורס, או קורס חדש.");
    if (isNew && !name) errs.push("חסר שם הקורס באנגלית: הוא שם התיקייה בדרייב.");
    if (isNew && !String(form.title || "").trim()) errs.push("חסר שם הקורס בעברית: הוא מוצג באתר.");
    const s = form.start == null || form.start === "" ? null : Number(form.start);
    let needStart = false;
    for (const { year, isNew: newYear } of rows) for (const semester of SEMESTERS) {
      const key = `${year}/${semester}`;
      if (!(form.cells || {})[key]) continue;
      const at = `${year} · ${SEM_TITLE[semester]}`;
      const raw = (form.over || {})[key] != null && (form.over || {})[key] !== "" ? form.over[key] : form.count;
      const count = Number(raw);
      const have0 = known ? (known.counts || {})[key] ?? null : null;
      const have = have0 === 0 ? null : have0;        // a course folder with no assignment yet starts its numbering like a new one
      if (!Number.isInteger(count) || count < 1 || count > max) { errs.push(`${at}: מספר המטלות הוא בין 1 ל-${max}.`); lines.push({ key, year, semester, count: 0, text: `${at} — …` }); continue; }
      let text;
      if (have !== null) {
        if (count <= have) errs.push(`${at}: אפשר רק להגדיל: שום דבר לא נמחק (יש ${have}).`);
        const top = highestNumber(state, key, name), a = top === null ? null : top + 1, z = top === null ? null : top + (count - have);
        text = `${at} — יתווספו ${top === null ? `${count - have} מטלות` : a === z ? `Assignment ${a}` : `Assignment ${a}–${z}`}`;
      } else {
        needStart = true;
        const range = s === null ? `${count} מטלות` : count === 1 ? `Assignment ${s}` : `Assignment ${s}–${s + count - 1}`;
        text = `${at} — ${have0 === 0 ? "מטלות ראשונות" : known ? "קורס חדש בתקופה" : "קורס חדש"}${newYear ? ", שנה חדשה" : ""}, ${range}`;
      }
      lines.push({ key, year, semester, count, text });
    }
    if (!lines.length) errs.push("צריך לסמן לפחות שנה וסמסטר אחד.");
    if (needStart && s === null) errs.push("צריך לבחור אם המטלות מתחילות ב-0 או ב-1.");
    return { ok: errs.length === 0, errs: [...new Set(errs)], lines };
  }
  // the bodies of POST api/course, one per line of the check, in its order
  function editBodies(opts, form0, state) {
    const form = addResolve(opts, form0);
    const known = (opts.courses || []).find((c) => c.name === form.course);
    const s = form.start == null || form.start === "" ? null : Number(form.start);
    return editCheck(opts, form, state).lines.map((l) => {
      const b = addBody(opts, { ...form, year: l.year, semester: l.semester, count: String(l.count) });
      // addBody sends no start where the course "has" 0 assignments (an empty folder): the server needs it there
      return known && (known.counts || {})[l.key] === 0 && s !== null ? { ...b, start: s } : b;
    });
  }
  // results: [{year, semester, res} | {year, semester, error}] → the lines to show, a cell at a time
  function editSummary(results) {
    const done = [], failed = [];
    for (const r of results || []) {
      const at = `${r.year} · ${SEM_TITLE[r.semester] || r.semester}`;
      if (r.error) failed.push(`${at} — ${r.error}`);
      else done.push(`${at} — נפתחו ${((r.res && r.res.created) || []).length} מטלות`);
    }
    return { done, failed };
  }

  // a row of the admin's log: the role it moved from and to, or the role given on "add"
  const accLogRole = (e) => (e.from && e.to && e.from !== e.to ? `${ROLE_NAMES[e.from]} ← ${ROLE_NAMES[e.to]}`
    : e.to && e.action === "add" ? ROLE_NAMES[e.to] : "");

  // ---------- "פרטי המטלה" (#details; dashboard/new_details.py, new_material.py): questions, rules, max grade, points, the sheet and the solution ----------
  // the labels grading gives the questions, as grading.question_labels: "<sheet> <number>"
  const labelsOf = (questions) => (Array.isArray(questions) ? questions : []).flatMap((q) => ((q && q.numbers) || []).map((n) => `${(q && q.sheet) || ""} ${n}`.trim()));
  // what the person edits, from GET api/new/details: points as numbers, "" for a question with none yet
  const detailsDraft = (v) => ({
    questions: ((v && v.questions) || []).map((q) => ({ sheet: q.sheet, numbers: [...(q.numbers || [])] })),
    rules: [...((v && v.rules) || [])], maxGrade: v ? v.maxGrade : "",
    points: ((v && v.points) || []).map((p) => (p.points == null ? "" : p.points)), confirm: false,
  });
  // "" when this screen may write the points; else why not (the server's own words): the key's or the rubric's hold them
  const POINTS_KEY = "למטלה יש מכוון: הניקוד נלקח ממנו";
  const POINTS_TABLE = "במטלה יש מחוון: הניקוד נלקח ממנו; משנים אותו שם";
  const pointsLocked = (v) => (v && v.key ? POINTS_KEY : v && v.pedagogyRubric ? POINTS_TABLE : "");
  // new questions, the points following their labels (a label that stays keeps its points, a new one has none)
  function detailsQuestions(d, questions) {
    const was = new Map(labelsOf(d.questions).map((l, i) => [l, d.points[i]]));
    return { ...d, questions, points: labelsOf(questions).map((l) => (was.has(l) ? was.get(l) : "")) };
  }
  // the first problem the server would refuse (its bounds: MAX_* in new_details.py), "" when none. With the view too,
  // points that would be sent must be one for every question
  function detailsCheck(d, v) {
    const qs = d.questions || [];
    if (!qs.length || qs.length > 40) return "צריך בין 1 ל-40 דפים של שאלות";
    const asWere = v && sameQuestions(qs, v.questions || []);         // not sent: a rubric's questions may have no sheet's name ("8", "11")
    for (const q of asWere ? [] : qs) {
      const sheet = String(q.sheet || "").trim();
      if (!sheet || sheet.length > 60 || /[\r\n]/.test(sheet)) return "שם הדף צריך להיות שורה אחת של 1 עד 60 תווים";
      const n = q.numbers || [];
      if (!n.length || n.length > 40 || !n.every((x) => Number.isInteger(x) && x >= 1 && x <= 999)) return `${sheet}: צריך מספרי שאלות שלמים בין 1 ל-999`;
      if (new Set(n).size !== n.length) return `${sheet}: מספר שאלה כפול`;
    }
    const seen = new Set();
    for (const l of labelsOf(qs)) { if (seen.has(l)) return `סעיף כפול: ${l}`; seen.add(l); }
    if (d.rules.length > 30 || d.rules.some((r) => !String(r).trim() || String(r).trim().length > 500)) return "כללי ההגשה: עד 30, כל אחד טקסט של עד 500 תווים";
    const g = Number(d.maxGrade);
    if (d.maxGrade === "" || d.maxGrade == null || !Number.isFinite(g) || g < 1 || g > 1000) return "הציון המרבי צריך להיות מספר בין 1 ל-1000";
    const labels = labelsOf(qs);
    for (let i = 0; i < d.points.length; i++) {
      const p = d.points[i];
      if (p === "" || p == null) continue;
      if (!Number.isFinite(Number(p)) || Number(p) < 0.5 || Number(p) > 1000 || !Number.isInteger(Number(p) * 2)) return `הניקוד של ${labels[i] || "סעיף"} צריך להיות בין 0.5 ל-1000, בקפיצות של חצי נקודה`;
    }
    if (v && detailsSendsPoints(d, v)) {
      const miss = labels.filter((l, i) => d.points[i] === "" || d.points[i] == null);
      if (miss.length) return `חסר ניקוד ל${miss.join(", ")}`;
    }
    return "";
  }
  const sameList = (a, b) => a.length === b.length && a.every((x, i) => String(x) === String(b[i]));
  const sameQuestions = (a, b) => a.length === b.length && a.every((q, i) => q.sheet === b[i].sheet && sameList(q.numbers || [], b[i].numbers || []));
  const pointsOf = (v) => (v.points || []).map((p) => (p.points == null ? "" : p.points));
  // the points go only where this screen writes them, when they changed (or the questions did, and the details keep points of their own)
  function detailsSendsPoints(d, v) {
    if (pointsLocked(v)) return false;
    const relabelled = !sameQuestions(d.questions, v.questions || []);
    return !sameList(d.points, pointsOf(v)) || (relabelled && (v.points || []).some((p) => p.from === "rubric"));
  }
  // the body of POST api/new/details: the course and assignment as the view echoes them, only what changed, `confirm`, and
  // the two acknowledgements only when they are given (ack: the number of works graded; sumAck: the person ticked the scaling)
  function detailsBody(d, v, ack, sumAck) {
    const b = { course: v.course, assignment: v.assignment };
    if (!sameQuestions(d.questions, v.questions || [])) b.questions = d.questions.map((q) => ({ sheet: String(q.sheet).trim(), numbers: q.numbers }));
    if (!sameList(d.rules, v.rules || [])) b.rules = d.rules.map((r) => String(r).trim());
    if (Number(d.maxGrade) !== Number(v.maxGrade)) b.maxGrade = Number(d.maxGrade);
    if (detailsSendsPoints(d, v) && d.points.every((p) => p !== "" && p != null)) b.points = d.points.map(Number);
    if (d.confirm) b.confirm = true;
    if (ack != null) b.ack = ack;
    if (sumAck) b.sumAck = true;
    return b;
  }
  // the points are approved as they are on the screen: nothing to tick
  const confirmSettled = (d, v) => !!(v && v.pointsConfirmed && !d.confirm && !detailsSendsPoints(d, v) && sameQuestions(d.questions, v.questions || []));
  const detailsDirty = (d, v) => { const b = detailsBody(d, v); return Object.keys(b).length > 2; };
  // "1-3, 7" → [1, 2, 3, 7]; null for anything else (empty, 0, a backwards range, a word)
  function parsePages(text) {
    const parts = String(text ?? "").split(",").map((x) => x.trim());
    const out = [];
    for (const part of parts) {
      const m = /^(\d+)(?:\s*-\s*(\d+))?$/.exec(part);
      if (!m) return null;
      const a = Number(m[1]), b = m[2] == null ? a : Number(m[2]);
      if (a < 1 || b < a || b - a > 200) return null;
      for (let i = a; i <= b; i++) out.push(i);
    }
    return out.length && out.length <= 200 ? out : null;
  }
  // what the rubric builder (plan B) needs, from the details view and the material view
  function materialsReady(v, mat) {
    const labels = (v && v.labels) || [];
    const sheet = !!(mat && mat.sheets && mat.sheets.length), solution = !!(mat && mat.solution);
    const points = labels.length > 0 && (v.points || []).every((p) => Number(p.points) > 0) && !!v.pointsConfirmed;
    const missing = [!sheet && "דף התרגיל", !solution && "הפתרון הרשמי", !points && "ניקוד מאושר לכל סעיף"].filter(Boolean);
    return { sheet, solution, points, missing };
  }


  // ---------- the rubric screen's state (GET api/new/rubric, dashboard/new_rubric.py; Plan B) ----------
  // The phase the screen is in. A build or an approval running on THIS computer is "building" / "publishing"; another
  // computer's fresh run lock with no job here is "elsewhere" (nothing is started over it); then the draft's step, where a
  // draft that was building with no job and no lock is "interrupted" (a restart lost the job); a draft that cannot be read
  // (draft.error) or a Draft folder with no State.json (draft.orphan) decides nothing and the files do; with no draft, the
  // delivered files: approved, delivered, or start.
  function rubricPhase(r) {
    r = r || {};
    const job = r.job, d = r.draft && !r.draft.error && !r.draft.orphan ? r.draft : null, f = r.file || {};
    if (job && job.running && job.kind === "build") return "building";
    if (job && job.running && (job.kind === "approve" || job.kind === "publish")) return "publishing";
    if (job && job.running && job.kind === "import") return "importing";                 // an existing rubric being read: its own phase (never a build, an approve or an approved draft)
    if (!r.lock && r.draft && !r.draft.error && !r.draft.orphan && r.draft.step === "importing") return "importing";   // the same, after a restart or a failed run: the screen says so and offers a new try (a lock with no job here is another computer's run: "elsewhere" below)
    if (job && job.running && job.kind === "round") return "approve";    // a remark round runs inside the approve phase (its progress is shown there), also while it opens the draft
    if (job && job.running && job.kind === "samples") return "samples";  // sample works graded by the draft: their own phase shows the progress, whatever the step
    // a running "calibrate" job has no line of its own: it reads the grading notes with no draft open (the phase stays "approved", where its progress is shown), and the draft it opens when it has dilemmas has the step "dilemmas"
    if (r.lock && !(job && job.running)) return "elsewhere";
    if (d) return d.step === "building" ? "interrupted" : ["dilemmas", "samples", "approve"].includes(d.step) ? d.step : "approve";
    if (!f.md && !f.pdf) return "start";
    return f.approved ? "approved" : "delivered";
  }
  // ---------- the grading skill of the assignment (GET api/new/rubric `skill`, POST publish; Plan B Task 13, item 20) ----------
  // what changed since the skill was built, as files a person knows: the course's settings are the one file with a name of their own
  const skillChange = (c) => (c === "Course settings.json" ? "הגדרות הקורס" : String(c));
  // one line on the screen: published and up to date, behind (which files), none yet, or why it cannot be read
  function skillLine(s) {
    if (!s) return "";
    if (s.error) return `הסקיל לא נקרא: ${s.error}`;
    const names = s.names || [], behind = s.behind || {};
    if (!names.length) return s.canPublish ? "עוד אין סקיל בדיקה למטלה הזו" : "עוד אין סקיל בדיקה למטלה הזו (אפשר לבנות אחרי שיש מחוון שנמסר ומזהה במודל)";
    const lagging = names.filter((n) => (behind[n] || []).length);
    if (!lagging.length) return `סקיל הבדיקה ${names.join(", ")} פורסם ומעודכן`;
    return `הסקיל מאחור: ${[...new Set(lagging.flatMap((n) => behind[n]))].map(skillChange).join(", ")}`;
  }
  // ---------- learned-rule proposals (rubric/learned.py, item 23): course-wide decisions and edits repeated on one question ----------
  // the source of one proposal in a line: where it came from, never a work's number (the server sends counts, labels and assignment names)
  const hwOf = (folder) => String(folder || "").replace(/^Assignment (\d+).*$/, "הגשה $1");
  const proposalLine = (p) => (p.kind === "edits"
    ? `בשאלה ${p.label} (${hwOf(p.from)}) הניקוד ${p.direction === "up" ? "הועלה" : "הורד"} בבדיקה ב-${p.count} עבודות`
    : `${p.label ? `בשאלה ${p.label} (${hwOf(p.from)})` : `ב${hwOf(p.from)}`} הוכרע לכל הקורס`);
  // may this person accept or dismiss a course's proposals: with no permissions list (me null) everyone; the admin; a course manager OF THIS
  // course (me.manages with no list of courses = all of them). The server is the gate (permissions.COURSE_MANAGE); this only hides the buttons
  const learnedMay = (me, courseFolder) => {
    if (!me || me.role === "admin") return true;
    const name = String(courseFolder || "").split("/").pop();
    return me.manages === true && (me.courses == null || (Array.isArray(me.courses) && me.courses.includes(name)));
  };
  const WAITING_FOR_MANAGER = "מחכה למנהל הקורס";
  // after a course-settings save: the skills of the course that do not have the saved settings yet (the save's `skillsBehind`)
  const skillsBehindLine = (list) => `הסקילים של ${list.length === 1 ? "מטלה אחת" : `${list.length} מטלות`} עוד לא מכירים את ההגדרות שנשמרו: הם נבנים מחדש במסך המחוון של המטלה (לבנות שוב).`;
  // before the approve click: a FIRST publish writes the team's standard grading options into the assignment's details; one that
  // already has a skill keeps its rules (assignment_skill.build / standard_options)
  const SKILL_FIRST = "הסקיל של המטלה הזו עוד לא פורסם. הפרסום הראשון כותב לפרטי המטלה את אפשרויות הבדיקה הרגילות של הצוות: הערות שלמות במקומן, בדיקה ידנית רק כשהספק בניקוד גדול, עמוד ארוך אחד לא נבדק, ועוד.";
  const SKILL_KEEPS = "למטלה הזו כבר יש סקיל מפורסם: הוא נבנה מחדש עם אותם כללי בדיקה, בלי לשנות אותם.";
  const publishNote = (s) => (s && s.published ? SKILL_KEEPS : SKILL_FIRST);
  // the button of the approved phase: the first build of the skill is "פרסום הסקיל" and asks a yes that says it writes the standard options;
  // a rebuild is "לבנות שוב" and asks nothing (it keeps the assignment's rules)
  const publishLabel = (s) => (s && s.published ? "לבנות שוב" : "פרסום הסקיל");
  const publishAsk = (s) => (s && s.published ? "" : `${SKILL_FIRST}\n\nלפרסם את הסקיל של המטלה?`);
  // the delivered phase: the line says where the skill stands, and that it is built by the approval
  const SKILL_AT_APPROVAL = "יתעדכן באישור";
  // why the last approve or publish of this computer did not leave a skill, or "": the approval itself stands (approve's `skill.error`), the
  // build's own refusal is the publish job's error
  function skillFailure(r) {
    const j = r && r.job;
    if (!j || j.running) return "";
    if (j.kind === "publish") return j.error || "";
    if (j.kind === "approve" && !j.error && j.result && j.result.skill && j.result.skill.error) return j.result.skill.error;
    return "";
  }
  // ---------- five sample works graded by the draft (rubric/samples.py; GET/POST api/new/rubric/samples; Plan B Task 12, item 19) ----------
  const SAMPLE_COST = "≈ $0.6–1.1 לעבודה";              // rubric.samples.COST: shown before the click (ruling 12: whoever clicks pays)
  // the yes before a run: the cost first, then how many works and that nothing is saved
  const samplesAsk = (n) => `${SAMPLE_COST} מהמנוי של Claude שלך, בערך 4–5 דקות לכולן. שום דבר לא נשמר בתיקיית המטלה ושום ציון לא נכתב.\n\nלבדוק ${Number(n) === 1 ? "עבודה אחת" : `${n} עבודות`} לפי הטיוטה?`;
  // a sample whose grading would ask a person: a part that cannot be read (unsure), a reason to look, or not graded at all
  const sampleFlagged = (r) => !!(r && (String(r.review || "").trim() || (Array.isArray(r.unsure) && r.unsure.some(Boolean)) || String(r.not_graded || "").trim()));
  // the works of a sample run (results of GET samples), by number only: [{number, grade, flagged, notes}]
  function sampleRows(results) {
    return (Array.isArray(results) ? results : []).filter((r) => r && r.number)
      .map((r) => ({ number: String(r.number), grade: r.grade, flagged: sampleFlagged(r), notes: Array.isArray(r.marks) ? r.marks.length : 0 }));
  }
  // what the last sample run of this computer came to (GET samples' view without results = state.samples, and state.job):
  // "none" | "running" | "touched" (Ruling T12-touched: kept, but those works' grading files changed meanwhile) | "error" |
  // "stopped" | "interrupted" (not finished, no error, no stop and no job here: a crash, a closed laptop) | "done"
  function sampleRunState(sv, job) {
    const s = sv || {}, j = job || {};
    if (j.running && j.kind === "samples") return "running";
    if (s.touched) return "touched";
    if (s.error || (j.kind === "samples" && j.error)) return "error";
    if (!s.at) return "none";
    if (s.stopped) return "stopped";
    return s.finished ? "done" : "interrupted";
  }
  // a sample's marks as the work view draws them: [{key, i, m, page, n}], by page and then from the top, numbered from 1
  function sampleMarks(result) {
    const out = ((result && result.marks) || []).map((m, i) => ({ key: `s${i}`, i, m, page: Number(m.page) || 0 }));
    out.sort((a, b) => a.page - b.page || (Number(a.m.y0) || 0) - (Number(b.m.y0) || 0));
    out.forEach((x, k) => { x.n = k + 1; });
    return out;
  }
  // ---------- remarks and remark rounds (rubric/remarks.py, rubric/rounds.py) ----------
  const REMARK_MAX = 1000;                               // characters of a remark (remarks.MAX_TEXT)
  const ROUND_COST = "≈ 10–30K טוקנים";                   // rubric.rounds.ROUND_COST, as measured; shown before the click (ruling 12: whoever clicks pays)
  const REMARK_SOURCES = { review: "מהבדיקה", sample: "מעבודה לדוגמה", rubric: "מהמסך" };
  const remarkSource = (s) => REMARK_SOURCES[s] || "";
  // what a typed remark may be: a line saying why not, or "" when it can be sent
  function remarkCheck(text) {
    const t = String(text == null ? "" : text).trim();
    if (!t) return "כותבים מה לשנות במחוון";
    return t.length > REMARK_MAX ? `ההערה ארוכה מדי: ${t.length} תווים, עד ${REMARK_MAX}` : "";
  }
  // where a remark is about, in a few words: "עבודה 0003 · דף קבוצות 11 · סעיף א"
  const remarkWhere = (r) => [r && r.number ? `עבודה ${r.number}` : "", r && r.q ? r.q : "", r && r.letter ? `סעיף ${r.letter}` : ""].filter(Boolean).join(" · ");
  // the body of POST api/new/rubric/remark from a typed remark ({text, q, letter}); empty fields are left out
  function remarkBody(A, d, source) {
    const out = { course: A.courseFolder, assignment: A.folder, text: String(d.text || "").trim(), source: source || "rubric" };
    for (const k of ["number", "q", "letter"]) if (d[k] != null && String(d[k]).trim() !== "") out[k] = String(d[k]).trim();
    return out;
  }
  // The remarks waiting to be sent (a "זו הערה למחוון" of an edited grade whose send was refused): a list of whole request bodies,
  // kept by app.js in localStorage. Pure: every function returns a new list.
  const pendingKey = (b) => [b.course, b.assignment, b.number || "", b.q || "", b.letter || "", b.source || "", String(b.text || "").trim()].join("\u0001");
  const pendingValid = (b) => !!(b && typeof b === "object" && String(b.text || "").trim() && b.course && b.assignment);
  // `body` added once: the same remark twice (a double click, a retry of the same save) is one entry
  function pendingAdd(queue, body) {
    const q = (queue || []).filter(pendingValid);
    return pendingValid(body) && !q.some((x) => pendingKey(x) === pendingKey(body)) ? [...q, body] : q;
  }
  // the ones of this course and assignment (the rubric screen shows only its own)
  const pendingFor = (queue, course, assignment) => (queue || []).filter((b) => pendingValid(b) && b.course === course && b.assignment === assignment);
  // after sending `body` the answer was `status` (0 = no answer, 200 = saved) and `data` (the server's answer): it goes only when it is saved
  // or when the server says the text itself can never be accepted (400 with kind "content"). A 409 (conflict copy, who holds it), a 500,
  // no answer and any 400 that is not about the content (an unreadable remarks file, still syncing) keep it for the next try.
  function pendingAfterSend(queue, body, status, data) {
    const done = status === 200 || (status === 400 && !!data && data.kind === "content");
    return (queue || []).filter((x) => !(done && pendingKey(x) === pendingKey(body)));
  }
  // one patch of a round as a line, as the skill's apply_patches prints it: "+ added row", "~ reworded row", "* note"
  function patchLine(p) {
    p = p || {};
    const where = [p.q, p.letter].filter((x) => x != null && String(x).trim() !== "").join(" ");
    if (p.action === "add") return `שורה חדשה, ${where}: ${p.desc} (${p.type}, מורידים ${p.regular})`;
    if (p.action === "reword") return `ניסוח חדש, ${where}: ${p.old_desc} ← ${p.desc}`;
    if (p.action === "note") return `הערה לסעיף, ${where}: ${p.note}`;
    if (p.action === "points" && p.desc) return `שינוי הורדה, ${where}: ${p.desc}: ${p.was != null && p.was !== "" ? `במקום ${p.was} מורידים ${p.regular}` : `מורידים ${p.regular}`}`;
    return `? ${where}: ${p.action || ""}`;
  }
  // the patches of a round a person may still tick (the indexes the server takes), and the ones already in the draft
  const patchesLeft = (round) => ((round && round.patches) || []).map((_, i) => i).filter((i) => !((round.accepted || []).includes(i)));
  // the yes before a round: the cost first, then the question
  const roundAsk = (n) => `${ROUND_COST} מהמנוי של Claude שלך, בדרך כלל כמה דקות. אפשר לצאת מהעמוד.\n\nלכנס את הוועדה על ${n} ${n === 1 ? "הערה" : "הערות"}?`;
  // ---------- calibration from graded works (rubric/calibration.py; GET api/new/rubric `calibration`, POST calibrate; Plan B Task 15, item 22) ----------
  const CALIBRATE_COST = "≈ 15–25K טוקנים";               // SKILL.md Step 7; rubric.calibration.COST: shown before the click (ruling 12: whoever clicks pays)
  // c = state.calibration {graded, needed, ok, cost, imported, last, error?}, job = state.job:
  // "none" (no answer yet) | "imported" (no rubric.json to calibrate) | "running" | "error" (the material cannot be read) | "waiting" (fewer works than the round needs) | "ready"
  function calibrationState(c, job) {
    if (!c) return "none";
    if (job && job.running && job.kind === "calibrate") return "running";
    if (c.imported) return "imported";
    if (c.error) return "error";
    if (Number(c.open) > 0) return "open";
    return c.ok ? "ready" : "waiting";
  }
  // the panel's one line: how many works of the CURRENT rubric were graded, and what is missing
  function calibrationLine(c, job) {
    const st = calibrationState(c, job);
    if (st === "none") return "";
    if (st === "imported") return "מחוון מיובא אי אפשר לכייל: הוא משתנה בייבוא מחדש";
    if (st === "error") return c.error;
    if (st === "open") return `יש ${c.open} דילמות כיול פתוחות מסבב קודם: פותחים את המחוון לעריכה ומכריעים בהן (או מוחקים אותן) לפני כיול נוסף`;
    const n = Number(c.graded) || 0;
    if (st === "waiting") return `כיול המחוון נפתח אחרי ${n + (Number(c.needed) || 0)} עבודות שנבדקו לפיו. עד עכשיו נבדקו ${n}`;
    return `כיול מ-${n} עבודות שנבדקו`;
  }
  // Ruling F-minors (b): graded works with no fingerprint that do not count (graded before the site delivered the rubric), in one line
  function calibrationUncounted(c) {
    const n = Number(c && c.uncounted) || 0;
    if (!n || c.imported) return "";
    return n === 1 ? "עבודה אחת נבדקה לפני שהמחוון נמסר מהאתר, ולכן אינה נספרת בכיול"
      : `${n} עבודות נבדקו לפני שהמחוון נמסר מהאתר, ולכן אינן נספרות בכיול`;
  }
  // the yes before a run: the cost first, then what is read and that nothing enters the rubric without a yes on the dilemma screen
  const calibrateAsk = (c) => `${CALIBRATE_COST} מהמנוי של Claude שלך, בערך כמה דקות. אפשר לצאת מהעמוד.\nהוועדה קוראת את דוחות הבדיקה של ${Number(c && c.graded) || 0} העבודות שנבדקו במחוון הנוכחי (מספרים בלבד, בלי שמות) ומציעה שורות וניסוחים. שום דבר לא נכנס למחוון בלי "כן" שלך במסך הדילמות, והניקוד לא משתנה.\n\nלכייל את המחוון?`;
  // how many works to give the committee by default: none below 5 (it builds from the solution alone), every one below 50, else 30
  // 30, or fewer when the assignment is small: 11 works stay out (6 for the new grader, 5 for the samples), at least 5 are read
  const buildDefaultY = (n) => { n = Number(n) || 0; return n < 5 ? 0 : Math.min(30, Math.max(5, n - 11)); };
  // what the number leaves for the checks after the build: "" when enough works stay out of it
  function buildLeftLine(y, n) {
    const left = (Number(n) || 0) - y;
    return left >= 9 ? "" : left > 0
      ? `${left === 1 ? "נשארת עבודה אחת" : `נשארות ${left} עבודות`} שהוועדה לא תקרא: הבודק החדש ו-5 העבודות לדוגמה יתחלקו בהן.`
      : "הוועדה תקרא את כל העבודות: הבודק החדש, שמנסה את המחוון על עבודות שלא נקראו, לא ירוץ.";
  }
  // the samples that the build has read too, when too few works were left out of it
  function samplesSeenLine(v) {
    const seen = ((v && v.seen) || []).length, all = ((v && v.next) || []).length;
    return !seen ? "" : `${seen === all ? "כולן" : seen === 1 ? "אחת מהן" : `${seen} מהן`} ${seen === 1 && all !== 1 ? "שימשה" : "שימשו"} גם לבנייה, כי לא נשארו מספיק עבודות אחרות.`;
  }
  // chips for "how many works": 10, 20, 30 that the assignment has, and all of them; only below 50 works (above, the default 30 is typed over)
  function buildChips(n) {
    n = Number(n) || 0;
    if (n < 5 || n >= 50) return [];
    return [...[10, 20, 30].filter((y) => y < n).map((y) => ({ y, label: String(y) })), { y: n, label: "כולן" }];
  }
  // what the person typed as the number of works: a whole number from 5 to the works pulled, else null
  function buildY(text, n) {
    const t = String(text ?? "").trim();
    if (!/^\d+$/.test(t)) return null;
    const y = Number(t);
    return y >= 5 && y <= (Number(n) || 0) ? y : null;
  }
  // what a build costs, before the click (ruling 12: whoever clicks pays): tokens of the person's own Claude subscription and minutes
  const buildCost = (y) => ({ tokens: 670000 + 14000 * Math.max(0, Number(y) || 0), minutes: "10–30" });
  const thousands = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  function buildCostLine(y) {
    const c = buildCost(y);
    return `כ-${thousands(c.tokens)} טוקנים מהמנוי של Claude שלך, ${c.minutes} דקות.`;
  }
  // the yes dialog: the cost first, then the question
  const buildAsk = (y) => `${buildCostLine(y)} אפשר לצאת מהעמוד.\n\nלהתחיל לבנות מחוון מ-${y} עבודות?`;
  // going on with a build that stopped: only what is not finished yet runs, so the full cost is the most it can be
  const resumeAsk = (y) => `ממשיכים רק את מה שלא הסתיים, מהמנוי של Claude שלך: פחות מבנייה שלמה (כ-${thousands(buildCost(y).tokens)} טוקנים). אפשר לצאת מהעמוד.\n\nלהמשיך את הבנייה מ-${y} עבודות?`;
  // the line under a running build (job.phase: rubric/build.py `job.step`): what it does now, and how far when it counts
  const JOB_PHASES = { prepare: "מכינים את דף התרגיל ואת העבודות", solutions: "כותבים את הפתרון המלא", committee: "הוועדה קוראת",
    merge: "היושב ראש מאחד את הדוחות למחוון", pdf: "בונים את ה-PDF", "new-grader": "בודק חדש מנסה את המחוון על עבודות שהוועדה לא ראתה",
    draft: "שומרים את הטיוטה", round: "הוועדה קוראת את ההערות וכותבת תיקונים", calibration: "הוועדה קוראת את דוחות הבדיקה ומציעה שורות וניסוחים",
    import: "מתמללים את המחוון מילה במילה", lint: "בודקים את המחוון מול פרטי המטלה" };
  function jobLine(job) {
    const j = job || {}, text = JOB_PHASES[j.phase];
    if (!text) return j.message || "";
    if (j.phase === "committee" && j.total) return `${text}: ${j.current} מתוך ${j.total}`;
    if (j.phase === "merge" && j.current > 1) return `${text} (ניסיון ${j.current} מתוך ${j.total})`;
    return text;
  }
  // why a build that began is not running (the draft waits at step "building"): the quota, a stop, a failure, or no job at all (a restart)
  function interruptedWhy(r) {
    const j = r && r.job && r.job.kind === "build" && !r.job.running ? r.job : null;
    if (!j) return "השרת במחשב הזה הופעל מחדש באמצע (או שהמחשב כבה), והבנייה נעצרה.";
    if (j.limit) return "המכסה של Claude נגמרה. כשהיא מתאפסת אפשר להמשיך מאיפה שנעצר.";
    if (!j.error) return "";
    return j.error.startsWith("הבנייה נעצרה") ? j.error : `הבנייה נעצרה: ${j.error}`;
  }
  // ---------- an existing rubric brought in (rubric/importing.py; POST api/new/rubric/import and import-text; Plan B, Task 11) ----------
  const IMPORT_ACCEPT = [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"];       // importing.ACCEPT
  const IMPORT_MAX = 30000000;                                                         // importing.MAX_BYTES
  const extOf = (name) => { const m = /(\.[^.\\/]+)$/.exec(String(name == null ? "" : name).trim()); return m ? m[1].toLowerCase() : ""; };
  // "" when the file may be sent, else the line saying why not (the server checks the same again)
  function importCheck(name, size) {
    const ext = extOf(name);
    if (!String(name || "").trim() || String(name).trim().startsWith(".") && !String(name).slice(1).includes(".")) return "לקובץ אין שם";
    if (!IMPORT_ACCEPT.includes(ext)) return `סוג הקובץ ${ext || "(בלי סיומת)"} לא נתמך. אפשר: ${IMPORT_ACCEPT.join(" ")}`;
    if (!(Number(size) > 0)) return "הקובץ ריק";
    return Number(size) > IMPORT_MAX ? "הקובץ גדול מדי (עד 30 MB)" : "";
  }
  // The tokens one transcription takes, estimated from the file's size alone (the browser does not count pages): 6,000 for the brief
  // and the answer's shape; a PDF page (about 150 KB) 3,000 (read as an image, written back as text); an image one page; text read once and written
  // once, about 3 bytes a token (a Word file's size is its compressed XML: it counts as much as that). Rounded up to a thousand.
  function importTokens(name, size) {
    const ext = extOf(name), n = Math.max(0, Number(size) || 0);
    let t;
    if (ext === ".pdf") t = 6000 + 3000 * Math.max(1, Math.ceil(n / 150000));
    else if ([".png", ".jpg", ".jpeg"].includes(ext)) t = 9000;
    else t = 6000 + 2 * Math.ceil(n / 3);
    return Math.ceil(t / 1000) * 1000;
  }
  const REIMPORT_LINE = "זה מחוון מיובא: אין לו טבלה לפתוח ולא סבב הערות. הוא משתנה בייבוא מחדש של קובץ חדש.";
  const importCostLine = (name, size) => `≈ ${thousands(importTokens(name, size))} טוקנים מהמנוי של Claude שלך, בדרך כלל כמה דקות.`;
  // the yes before the transcription: the cost first (whoever clicks pays), then the question; a stopped import starts over (the draft that is there goes aside, not away)
  const importAsk = (name, size, restart) => `${importCostLine(name, size)} אפשר לצאת מהעמוד.\n\n${restart ? "הטיוטה הקיימת תעבור הצידה (לא תימחק). " : ""}לתמלל את ${name} ולהפוך אותו לטיוטה?`;
  // the import's points table against what grading uses now (expected = {label of the assignment: points}); `kind` says what a row is:
  // same, differs (a points change: approve asks for a yes with the number of works), unmatched (blocks) or missing (the rubric does not mention it)
  function importRows(info, expected) {
    const now = expected || {}, rows = [], seen = new Set();
    for (const p of (info && info.points) || []) {
      const got = Number(p.points), exp = p.match != null && now[p.match] != null ? Number(now[p.match]) : null;
      if (p.match != null) seen.add(p.match);
      rows.push({ label: p.label, match: p.match == null ? null : p.match, got, expected: exp, ok: exp != null && exp === got,
        kind: exp == null ? "unmatched" : exp === got ? "same" : "differs" });
    }
    for (const label of Object.keys(now)) if (!seen.has(label)) rows.push({ label, match: label, got: null, expected: Number(now[label]), ok: false, kind: "missing" });
    return rows;
  }

  const RUBRIC_STEPS = [["build", "חומרים ובנייה"], ["dilemmas", "דילמות (רשות)"], ["samples", "5 עבודות לדוגמה (רשות)"], ["approve", "אישור"]];
  // which of the four steps is done, now or waits in each phase
  const STEP_NOW = { start: 0, importing: 0, building: 0, interrupted: 0, elsewhere: 0, dilemmas: 1, samples: 2, approve: 3, publishing: 3, delivered: 3, approved: 4 };
  // with the state of the screen (`r`): an optional step that was passed over says so ("passed") and has no check mark, and the
  // steps of an open draft can be opened (`go`) while nothing runs
  function rubricSteps(phase, r) {
    const now = STEP_NOW[phase] ?? 0, drafted = !!(r && r.draft && ["dilemmas", "samples", "approve"].includes(phase));
    const idle = drafted && !r.lock && !(r.job && r.job.running), D = (r && r.dilemmas) || {}, open = Number(D.open) || 0;
    return RUBRIC_STEPS.map(([key, label], i) => {
      const st = { key, label, state: i < now ? "done" : i === now ? "now" : "wait" };
      if (drafted && i < now) {
        if (key === "dilemmas" && open) { st.state = "passed"; st.note = open === 1 ? "אחת פתוחה" : `${open} פתוחות`; }
        else if (key === "dilemmas" && !Number(D.decided)) { st.state = "passed"; st.note = "אין"; }
        if (key === "samples" && !(r.samples && Number(r.samples.count) > 0)) { st.state = "passed"; st.note = "לא נבדקו"; }
      }
      if (idle && i > 0 && i !== now) st.go = true;
      return st;
    });
  }
  // what the start screen lists (rubric.materials): each item, whether it is there and where a missing one is fixed. The points
  // are "confirmed" when the details say so, or the key / a delivered rubric holds them (the server says true)
  function startItems(m) {
    m = m || {};
    const items = [
      { key: "sheet", label: "דף התרגיל", ok: !!(m.sheet && m.sheet.length), link: "#details" },
      { key: "solution", label: "הפתרון הרשמי", ok: !!m.solution, link: "#details" },
      { key: "points", label: "ניקוד לכל סעיף", ok: !!m.points, link: "#details" },
      { key: "confirmed", label: "אישור הניקוד", ok: !!m.pointsConfirmed, link: "#details" },
      { key: "submissions", label: "עבודות שנמשכו", ok: Number(m.submissions) > 0, link: "#pull" },
    ];
    const missing = items.filter((i) => !i.ok).map((i) => i.label);
    return { items, missing, ready: !missing.length };
  }
  // how long another computer's run lock has been held, in minutes (null when the time cannot be read)
  function lockAgeMinutes(lock, now) {
    const t = lock && lock.since ? new Date(lock.since).getTime() : NaN;
    return Number.isFinite(t) ? Math.max(0, Math.round((now - t) / 60000)) : null;
  }
  function lockLine(lock, now) {
    const t = lock && lock.since ? new Date(lock.since) : null, age = lockAgeMinutes(lock, now);
    if (age == null) return `${lock && lock.who ? lock.who : "מחשב אחר"} בונה את המחוון עכשיו.`;
    const hh = String(t.getHours()).padStart(2, "0"), mm = String(t.getMinutes()).padStart(2, "0");
    const ago = age < 60 ? `${age} דקות` : `${Math.floor(age / 60)} שעות`;
    return `${lock.who} בונה את המחוון, מאז ${hh}:${mm} (לפני ${ago}).`;
  }


  // ---------- the table editor, reopening and approve (rubric/edit.py; Plan B, Task 6) ----------
  const ERROR_TYPES = ["הבנה", "חוסר", "חישוב", "סימון", "נימוק חסר"];       // validate_rubric.TYPES
  const num = (x) => (Number.isFinite(Number(x)) ? Number(x) : 0);
  // the strict deduction of a plain whole number: the regular one + 1, at most the section's points (the validator's rule);
  // null for anything else (a range, "עד 3"): the file's own strict stays
  function strictOf(regular, sectionPoints) {
    if (!/^\s*\d+\s*$/.test(String(regular))) return null;
    return Math.min(Number(regular) + 1, Number(sectionPoints));
  }
  // an error row with a new regular deduction, and its strict (the stored one when the regular is not a whole number)
  function setRegular(err, value, sectionPoints) {
    const v = String(value).trim(), s = strictOf(v, sectionPoints);
    return { ...err, regular: v, strict: s == null ? err.strict : String(s) };
  }
  // a copy of the table whose points follow its steps: a section = the sum of its steps, a question = the sum of its sections × count
  function withPoints(r) {
    const out = JSON.parse(JSON.stringify(r || {}));
    for (const q of out.questions || []) {
      let total = 0;
      for (const sec of q.sections || []) {
        sec.points = (sec.steps || []).reduce((p, st) => p + num(st.points), 0);
        total += sec.points * (Math.floor(num(sec.count)) || 1);
      }
      if ((q.sections || []).length) q.points = total;
    }
    return out;
  }
  // per question of the table: its total (sections × count) against what grading uses now (`points`, by assignment label, as
  // GET api/new/rubric/table gives it). Which labels a question sets is what the server says (`matches`, per question
  // [{label, letter}], from deliver.label_matches, the one mapping): the JS never cuts a label to find its question or section
  // ("8א" of "וקטורים 8" and "8" of "וקטורים 8" are the server's to say, Ruling L1b). Without `matches` (an older server),
  // the label that ends with `n`. A difference (ok false) is shown as a warning, never a block: the new total takes effect at
  // approve, after a yes
  function tableTotals(r, points, matches) {
    const keys = Object.keys(points || {});
    return ((r && r.questions) || []).map((q, i) => {
      const n = String(q.n == null ? "" : q.n).trim();
      const total = (q.sections || []).length
        ? q.sections.reduce((p, sec) => p + num(sec.points) * (Math.floor(num(sec.count)) || 1), 0) : num(q.points);
      // section-level labels ("9א"): the server says which labels a question sets (matches, the one mapping, deliver.question_labels);
      // each is compared on its own, with the points of its section (× count, shared by the letters of a section)
      const mine = ((matches && matches[i]) || []).filter((m) => m.letter);
      if (mine.length) {
        const parts = mine.map((m) => {
          const t = (q.sections || []).reduce((p, sec) => {
            const letters = String(sec.letter == null ? "" : sec.letter).split(",").map((x) => x.trim()).filter(Boolean);
            return letters.includes(m.letter) ? p + num(sec.points) * (Math.floor(num(sec.count)) || 1) / (letters.length > 1 ? letters.length : 1) : p;
          }, 0);
          const e = num((points || {})[m.label]) || null;
          return { label: m.label, total: t, expected: e, ok: e == null || e === t };
        });
        const known = parts.every((x) => x.expected != null);
        return { label: n, total, expected: known ? parts.reduce((p, x) => p + x.expected, 0) : null, ok: parts.every((x) => x.ok), parts };
      }
      // question level: the label the server says (letter ""); without one, the label that ends with `n`
      const said = ((matches && matches[i]) || []).find((m) => !m.letter);
      const label = said ? said.label : n ? keys.find((k) => k === n || k.endsWith(" " + n)) : undefined;
      const expected = label !== undefined && num((points || {})[label]) ? num(points[label]) : null;
      return { label: label !== undefined ? label : n, total, expected, ok: expected == null || expected === total };
    });
  }
  // the one warnings banner of the table screen: what the server says the table and the assignment's labels disagree on
  // (`coverage` of GET api/new/rubric/table, Ruling L1c: a section with no label, a label with no section; no edit on the
  // screen changes them) and what the last save said (`msg.warnings`), each line once
  function tableWarnings(data, msg) {
    const out = [];
    for (const w of [...((data && data.coverage) || []), ...((msg && msg.warnings) || [])]) if (!out.includes(w)) out.push(w);
    return out;
  }
  // Ruling F2-render-hash: State.json and rubric.json came from another computer, its Rubric.md / Rubric.pdf not yet (draft.syncing)
  const SYNCING_LINE = "הטיוטה עוד מסתנכרנת ממחשב אחר: יש לחכות שהסנכרון יסתיים ולנסות שוב";
  // the yes before a discard (Ruling F3-discard-remarks): the remarks its rounds handled come back open; how many, from the state the
  // screen has (the ids in r.rounds that are not open now; the server counts the same from the files)
  function discardAsk(r) {
    const open = new Set((((r && r.remarks) || {}).open || []).map((x) => x && x.id));
    const back = new Set();
    for (const round of (r && r.rounds) || []) for (const id of (round && round.remarks) || []) if (!open.has(id)) back.add(id);
    const n = back.size;
    const more = n === 1 ? "\nהערה אחת שטופלה בסבבי הטיוטה תחזור להיות פתוחה." : n > 1 ? `\n${n} הערות שטופלו בסבבי הטיוטה יחזרו להיות פתוחות.` : "";
    return `לזרוק את הטיוטה?\nהשינויים שנערכו בה יאבדו, והמחוון שנמסר נשאר כמו שהוא.${more}`;
  }
  // what stands between the draft and its approval: not rendered from the table as it is blocks (or still syncing from another
  // computer); open dilemmas and no sample works only warn (r.dilemmas / r.samples come with their tasks: absent = nothing known, and
  // the samples line shows)
  function approveGates(r) {
    r = r || {};
    const gates = [];
    if (r.draft && r.draft.syncing === true) gates.push({ text: SYNCING_LINE, blocking: true });     // Ruling F2: the files are not here yet
    else if (!r.draft || r.draft.rendered !== true) gates.push({ text: "ה-PDF וה-Rubric.md לא נבנו מהטבלה כמו שהיא עכשיו: בונים אותם שוב לפני האישור", blocking: true });
    const imported = !!(r.table && r.table.kind === "imported");
    if (r.table && r.table.problems && r.table.problems.length) {
      if (imported) for (const p of r.table.problems) gates.push({ text: p, blocking: true });           // an import: each line names its label
      else gates.push({ text: "בטבלה יש שגיאות שצריך לתקן לפני האישור", blocking: true });
    }
    if (imported && /\[\?\]/.test(r.table.markdown || "")) gates.push({ text: "במחוון נשארו סימוני [?] (מילים לא ברורות): אפשר לאשר, והבדיקה תקרא אותם כמו שהם", blocking: false });
    const open = r.dilemmas && Number(r.dilemmas.open) || 0;
    if (open > 0) gates.push({ text: `עוד ${open} דילמות פתוחות: אפשר לאשר, והבדיקה תכריע בהן לפי הכללים`, blocking: false });
    const remarks = ((r.remarks || {}).open || []).length;
    if (remarks) gates.push({ text: `${remarks === 1 ? "הערה אחת" : `${remarks} הערות`} על המחוון עוד לא נכנסו אליו: אפשר לאשר גם ככה, והן יישארו פתוחות`, blocking: false });
    if (!(r.samples && Number(r.samples.count) > 0)) gates.push({ text: "לא נבדקו עבודות לדוגמה לפי הטיוטה: אפשר לאשר גם בלי", blocking: false });
    return gates;
  }
  // the dilemmas of a draft (GET api/new/rubric/dilemmas): how many wait and how many were decided
  // formulas as Claude writes them, in the shapes plain-math.js draws: \frac32, an arrow over a letter, a small matrix in one line
  function mathReady(text) {
    return String(text == null ? "" : text)
      .replace(/\\[dt]?frac\s*(\d)\s*(\d)/g, "\\frac{$1}{$2}")
      .replace(/\\(?:vec|overrightarrow)\s*(?:\{([^{}]*)\}|([A-Za-z]))/g, (_, a, b) => { const x = (a || b || "").trim(); return x.length === 1 ? `${x}\u20d7` : x; })
      .replace(/\\begin\{([pbv]?)matrix\}([\s\S]*?)\\end\{\1matrix\}/g, (_, k, body) => {
        const rows = body.split("\\\\").map((r) => r.split("&").map((c) => c.trim()).join(", ")).filter(Boolean).join("; ");
        return k === "b" ? `[${rows}]` : k === "v" ? `|${rows}|` : `(${rows})`;
      });
  }
  // a form field without an id, found again after the page is drawn: its tag and data-* attributes (a radio: its value too)
  function fieldSelector(el) {
    const tag = String((el && el.tagName) || "").toLowerCase(), data = Object.entries((el && el.dataset) || {});
    if (!["input", "textarea", "select"].includes(tag) || !data.length) return "";
    const q = (v) => String(v).replace(/["\\]/g, "\\$&").replace(/\n/g, "\\a ");
    const attrs = data.map(([k, v]) => `[data-${k.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())}="${q(v)}"]`);
    return tag + attrs.join("") + (el.type === "radio" ? `[value="${q(el.value)}"]` : "");
  }
  // where a dilemma came up: the work's number when it is known, else how many times it was seen
  const dilemmaSeen = (d) => (d && d.work ? `עלתה בעבודה ${d.work}` : d && d.seen ? (d.seen === 1 ? "נראה בעבודה אחת" : `נראה ב-${d.seen} עבודות`) : "");
  function dilemmaCounts(items) {
    const list = Array.isArray(items) ? items : [];
    const decided = list.filter((d) => d && d.decision).length;
    return { open: list.length - decided, decided };
  }
  const SCOPE_LABELS = { section: "בסעיף", assignment: "בכל המטלה", course: "הצעה לכל הקורס" };
  const scopeLabel = (scope) => SCOPE_LABELS[scope] || "";
  const SOURCE_LABELS = { "new-grader": "בודק חדש", lint: "בדיקת המחוון", import: "ייבוא", calibration: "כיול", sample: "עבודה לדוגמה", manual: "של בודק" };
  const sourceLabel = (source) => SOURCE_LABELS[source] || "";
  // what a card's answer is: the option picked (an index) or my own words, and where it goes: "נוגע לכל הקורס" is a proposal for the
  // course, else a dilemma about a section is decided in that section and any other for the whole assignment. null = nothing answered
  function dilemmaDecision(card, item) {
    card = card || {};
    const options = (item && item.options) || [];
    const text = card.pick === "other" ? String(card.other || "").trim() : card.pick != null && card.pick !== "" ? String(options[Number(card.pick)] || "").trim() : "";
    if (!text) return null;
    return { text, scope: card.course ? "course" : item && item.section ? "section" : "assignment" };
  }
  // the yes before an approval that changes the points of questions already graded (409 pointsChange of POST approve)
  function pointsAsk(pc) {
    pc = pc || {};
    const lines = Object.keys(pc.now || {}).filter((k) => (pc.new || {})[k] !== pc.now[k]).map((k) => `${k}: ${pc.now[k]} ← ${pc.new[k]}`);
    return `האישור משנה את הניקוד של שאלות ש-${pc.count} עבודות כבר נבדקו (או נבדקות) לפיהן:\n${lines.join("\n")}\nהעבודות האלה לא נבדקות מחדש לבד. להמשיך באישור?`;
  }

  // MiKTeX on this computer (GET api/new/tex: {found, checked, ok, message, install, check}; install and check are the views of
  // the two background jobs): the one line of the tex panel
  const TEX_INSTALL_ASK = "להתקין MiKTeX במחשב הזה?\nההתקנה היא של התוכנה שבונה את ה-PDF של המחוון: בערך ג'יגה אחד, 5 עד 15 דקות. היא עשויה להתקין גם Python 3.12 ושתי חבילות של Python (pymupdf ו-pillow), ואפשר להמשיך לעבוד בינתיים.";
  const texBusy = (t) => !!(t && ((t.install && t.install.running) || (t.check && t.check.running)));
  function texLine(t) {
    if (!t) return "";
    if (t.install && t.install.running) return t.install.message || "מתקינים MiKTeX…";
    if (t.check && t.check.running) return "בודקים שה-PDF נבנה…";
    if (t.install && t.install.error) return t.install.error;
    if (t.check && t.check.error) return t.check.error;
    if (!t.found) return "חסר MiKTeX במחשב הזה: התקנה של בערך ג'יגה אחד, 5 עד 15 דקות";
    if (!t.checked) return "MiKTeX נמצא ועוד לא נבדק: כדאי ללחוץ על בדיקה";
    return t.ok ? "MiKTeX מוכן" : t.message ? `MiKTeX לא מוכן: ${t.message}` : "MiKTeX לא מוכן";
  }

  // ---------- regrade on a new rubric (item 21): GET api/new/rubric/stale ----------
  // s = {older, unknown, mine, free, others: {holder: count}, approved}: unapproved works graded with an older rubric (older), or with
  // none recorded (unknown, shown apart). mine/free are what the button may send; others' works are only counted by holder
  const STALE_FALLBACK_USD = 0.6;     // a work's price before any grading run of this folder was measured
  const workWord = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
  // the numbers of my and free works among the older ones, and the unknown ones too when asked; sorted
  const staleIds = (s, includeUnknown) => {
    if (!s) return [];
    const ok = new Set([...(s.mine || []), ...(s.free || [])]);
    const pool = new Set([...(s.older || []), ...(includeUnknown ? (s.unknown || []) : [])]);
    return [...pool].filter((n) => ok.has(n)).sort();
  };
  const staleHolders = (s) => Object.entries((s && s.others) || {}).sort((a, b) => a[0].localeCompare(b[0], "he"));
  // the panel's headline: how many, and who holds the works that are not mine to regrade
  function staleLine(s) {
    const n = s && s.older ? s.older.length : 0;
    if (!n) return "";
    const head = n === 1 ? "עבודה אחת לא מאושרת נבדקה במחוון קודם" : `${n} עבודות לא מאושרות נבדקו במחוון קודם`;
    const held = staleHolders(s);
    return held.length ? `${head} (${held.map(([who, k]) => `${workWord(k, "עבודה אחת", "עבודות")} אצל ${who}`).join(", ")}: לא נבדקות כאן)` : head;
  }
  // what a regrade of `n` works costs: the average of this folder's grading runs, or $0.6 a work when none was measured
  const staleCost = (n, perWorkUsd) => Math.round(n * (perWorkUsd > 0 ? perWorkUsd : STALE_FALLBACK_USD) * 100) / 100;
  // the yes: how many works and what it costs; nothing starts without it
  const staleAsk = (n, perWorkUsd) => `לבדוק שוב ${workWord(n, "עבודה אחת", "עבודות")} במחוון הנוכחי? ` +
    `העלות בערך $${staleCost(n, perWorkUsd)} (${perWorkUsd > 0 ? `$${perWorkUsd} לעבודה, לפי הבדיקות שרצו כאן` : `$${STALE_FALLBACK_USD} לעבודה: עוד לא נמדד כאן`}) ממנוי ה-Claude שלך. ` +
    "הציון וההערות של העבודות האלה יוחלפו, ועבודה מאושרת לא נבדקת שוב.";
  // When to ask the server again (state = the S.stale of the page, now = {aid, sig, model, run}): never while a grading run is going
  // (its buttons are off and every poll moves `sig`: one read when the run ends), otherwise when the assignment, its sig or the
  // model of the quote changed. staleKeep: what stays on screen while the new answer comes: the last one of the same assignment
  const staleNeeds = (state, now) => !now.run && !(state && state.aid === now.aid && state.sig === now.sig && state.model === now.model);
  const staleKeep = (state, aid) => (state && state.aid === aid ? state.data || null : null);
  const STALE_UNKNOWN = "גם עבודות שלא נרשם איזה מחוון בדק אותן";

  const NM = { shortLabels, gradeLeft, staleIds, staleNeeds, staleKeep, staleHolders, staleLine, staleCost, staleAsk, STALE_UNKNOWN, STALE_FALLBACK_USD, publishLabel, publishAsk, SKILL_AT_APPROVAL, skillsBehindLine, proposalLine, learnedMay, WAITING_FOR_MANAGER, skillLine, skillChange, publishNote, skillFailure, SKILL_FIRST, SKILL_KEEPS, SAMPLE_COST, samplesAsk, sampleRows, sampleMarks, sampleRunState, pendingAdd, pendingFor, pendingAfterSend, REMARK_MAX, ROUND_COST, remarkSource, remarkCheck, remarkWhere, remarkBody, patchLine, patchesLeft, roundAsk, CALIBRATE_COST, calibrationState, calibrationLine, calibrationUncounted, calibrateAsk, ERROR_TYPES, strictOf, setRegular, withPoints, tableTotals, tableWarnings, SYNCING_LINE, discardAsk, approveGates, dilemmaCounts, scopeLabel, sourceLabel, dilemmaDecision, pointsAsk, texLine, texBusy, TEX_INSTALL_ASK, rubricPhase, IMPORT_ACCEPT, IMPORT_MAX, REIMPORT_LINE, importCheck, importTokens, importCostLine, importAsk, importRows, buildDefaultY, buildChips, buildY, buildCost, buildCostLine, buildAsk, jobLine, interruptedWhy, rubricSteps, startItems, lockAgeMinutes, lockLine, labelsOf, detailsDraft, pointsLocked, POINTS_KEY, POINTS_TABLE, detailsQuestions, detailsCheck, detailsBody, detailsDirty, detailsSendsPoints, parsePages, materialsReady,
    courseName, coursesOf, SEMESTERS, SEM_TITLE, periodsOf, yearsOf, coursesIn, slotOf, lastPulled, viewPeriod, settle,
    usageLine, commonMistakes, readyComments, activity, statsOf, statsTiles, histBars, topMistakes,
    chooseCourse, chooseAssignment, goToPeriod, pickers, periodTitle, chooseLine, countsOf, mathReady, dilemmaSeen, fieldSelector, buildLeftLine, samplesSeenLine, resumeAsk, pointsOnly, POINTS_ONLY, confirmSettled, stageOf, finished, pulledOf, currentOf, gradesOf, mean, median, FILTERS, filterWorks, pointsAfterEdits,
    uploadNumbers, FEMALE, greeting, freeLines, moodleGrade,
    NO_GRADES_LINE, feedbackOnly, gradedBefore, UND_KIND, understandRows, applySetting, settingIn,
    CS_LEVELS, CS_MODES, CS_MAX, csDraft, csBody, csCheck, csDirty, tableRanges, MOODLE_SAMPLES, moodleSamples, localIso,
    gNum, moodleTry, ownMoodlePolicy, csConflict,
    settingsLine, gradeInfo, gradeCount, gradeChips, GRADE_INSTR, GRADE_CLAUDE, gradeBody, regradable, regradeBody, gradeProgress, gradeEnd,
    parseMoodleId, pullBody, pullPhase, pullProgress, pullsOf, uploadScopeOk, numList, batchNotes, sendFor, sendText, sendPct, RESUMABLE,
    gradeOff, claudeVia, GRADE_NO_KEY, gradeIds, sendResume, runBlock, returnOwner, pullOwner, verifyAdvice, pullManualCmd,
    needsPerson: hasKind, flagged: kindSet, normLabel, pointAt, stepDeduct, handedOf, marksShort, resendBody, questionOf, reviewable, BOX, sendBox, newBox, noteText, draftEdits, markItems, isChanged, reviewBody,
    subSig, gradeFor, saveBlock, FIRST_FIRST, firstGrade, firstDraft, halfPoint, firstCheck, firstBody, firstDirty, firstZero,
    courseGroups, handedSet, reviewHanded, courseOf, GRADE_TARGET, partialSaved, partialTitle, goneKeys, goneAssignments,
    KEY_ACCEPT, KEY_REMOVE_CONFIRM, keyQuestions, keyDraft, keyMissing, keyHint, b64, keyPoints, keyBody, keyDirty,
    GRADE_MODELS, claudeOf, claudeWith, parallelOf, ltrParts,
    MOODLE_ORIGIN, RELAY_PATH, relayAsk, gradesOnlyText, gradesOnly,
    READY_POLL_MS, READY_GIVE_UP_MS, readyStep,
    admin, syncLines, syncWarn, integrityOf, INTEGRITY_LEVEL,
    REF_FIELDS, REF_TITLES, refRows, refField,
    MAY, denied, sees, NO_WORKS, ACT_THING, COPY_KIND, copyingView, actDenied, ROLE_NAMES, roleName, firstName, hello,
    accManages, accToggled: toggled, ACC_OFFERED, ACC_ROLE_TEXT, ACC_ACTIONS, accPeople, accCard, accBody, accCourseClick, accRoleAsks, accAsk,
    accAddBody, accCourseBody, accLogRole, addInit, addCheck, addBody, addResolve, addSettle, addLanding, addToast,
    EDIT_NOT_ADMIN, editInit, editRows, editCheck, editBodies, editSummary };
  if (typeof module === "object") module.exports = NM; else root.NM = NM;
})(this);
