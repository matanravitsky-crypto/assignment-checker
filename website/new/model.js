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

  const coursesOf = (state) => (state.courses || []).map((c) => ({
    id: c.id, name: c.name, folder: c.folder, assignments: (state.assignments || []).filter((a) => a.courseId === c.id),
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

  // an assignment is finished when every stage is: works pulled since the last return open it again
  const finished = (a) => !!a && !a.empty && Object.values(stageOf(a)).every((x) => x === "done");
  // a course's assignments that have works in their folder
  const pulledOf = (list) => (list || []).filter((a) => !a.empty && countsOf(a).pulled > 0);
  // the assignment a course is "at": the first pulled one not finished yet, else the last pulled, else the first slot
  const currentOf = (list) => {
    const real = pulledOf(list);
    return real.find((a) => !finished(a)) || real[real.length - 1] || (list || [])[0] || null;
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

  const deductOf = (m) => Number(m && m.deduct) || 0;
  // a mark's part is its question's label; spaces don't count (the current site's normLabel)
  const normLabel = (t) => String(t ?? "").replace(/\s+/g, "");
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
  const isChanged = (sub, d) => !!d && (markItems(sub, d).length > 0 || feedbackOf(sub, d) !== ((sub.feedback ?? "") || ""));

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
      ...(handed && sub.courseGrade == null ? { submitted: handed } : {}),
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

  // why this work can't be saved from here ("" = it can): no rubric, no points to start from, being graded, over the rubric
  function saveBlock(a, sub, pts) {
    const rubric = (a && a.rubric) || [];
    if (a && a.noRubric) return `אין ציונים בלי מחוון: ${a.noRubric}`;
    if (!rubric.length) return "למטלה אין מחוון עם ניקוד לכל סעיף, ולכן אין כאן ניקוד לשמור.";
    if (sub.status === "grading") return "העבודה נבדקת עכשיו במחשב הזה. אפשר לשמור אחרי שהבדיקה שלה מסתיימת.";
    const q = sub.q || [];
    if (sub.score == null || q.length !== rubric.length || q.some((x) => !Number.isFinite(Number(x)))) {
      return "לעבודה הזו עוד אין ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה). ציון ראשון נותנים בבדיקה הידנית באתר הנוכחי.";
    }
    const over = rubric.map((r, i) => ({ r, p: Number((pts || [])[i]) || 0 })).filter((x) => x.p > Number(x.r.points));
    return over.length ? `הניקוד עובר את המחוון: ${over.map((x) => `הניקוד של ${x.r.label} (${x.p}) עובר את המחוון (${x.r.points})`).join("; ")}. `
      + "כנראה העבודה נבדקה לפי חלוקה אחרת של הניקוד; נותנים לה ניקוד מחדש בבדיקה הידנית באתר הנוכחי." : "";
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
    if (m.mode === "share") return null;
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
  const CS_LEVELS = ["lenient", "normal", "strict"], CS_MODES = ["grade", "fixed", "share", "table"];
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

  // The course's assignments whose Moodle grade keeps a policy of their own (moodle_grade in Assignment details.json):
  // the course's setting does not touch them (grades.course_policy, to_moodle). /api/state shows the policy as
  // `coursePolicy`, built with the course's settings of when the assignment's view was built: under the course's
  // "share" (`courseMode`, the mode read now) every assignment without one of its own shows {perQuestion: "share"} too,
  // so then only a policy that counts a question otherwise ("any") can be told apart. An own `moodle_grade` that is not
  // a policy at all doesn't show in the state, so it is not listed
  function ownMoodlePolicy(assignments, courseMode) {
    return (Array.isArray(assignments) ? assignments : []).filter((a) => a && !a.empty && a.coursePolicy
      && (courseMode !== "share" || (a.coursePolicy.perQuestion || "share") !== "share"));
  }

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
  // and said no. While it still checks (or health was not asked yet) the server decides, and says what is missing
  const gradeOff = (state, health) => !!state && state.claude === false && !!health && health.checking === false;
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

  // a grading run as GET api/grade gives it, and the line at its end (website/app.js followGrade)
  function gradeProgress(job) {
    const done = Object.keys((job && job.done) || {}).length, total = Number(job && job.total) || 0;
    return { done, total, pct: total ? Math.round((100 * Math.min(done, total)) / total) : 0,
      text: job && job.stopping ? `עוצר… (נבדקו ${done})` : `נבדקו ${done} מתוך ${total}…` };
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
  const sendText = (job) => (job.phase === "grades" ? "מעלה את הציונים למודל…" : `מעלה קובץ ${Math.min((job.done || 0) + 1, job.total || 1)} מתוך ${job.total}…`);
  const sendPct = (job) => (job && job.total ? Math.round((100 * (job.done || 0)) / job.total) : 0);
  // a stop that "המשך" may resume. "mismatch" (Moodle imported, the numbers are off) and "stale" are not: a person
  // checks Moodle and prepares again, so nothing is imported twice by one click (tests/moodle/test_send_run.py)
  const RESUMABLE = ["needs_login", "user", "error"];
  // "המשך" on a stopped upload (website/app.js startLocalSend(batch_id)): the same batch. A dry run goes on as a dry run,
  // so "המשך" never turns it into a real upload: that takes the confirm panel's own "כן, להעלות". null: no "המשך"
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
  // the manual pull's command (CLAUDE.md): an empty slot's first ingest also names its folders
  const pullManualCmd = (a) => `python -m moodle ingest ${a.moodleId || "<מזהה>"}${a.empty ? ` --course "${a.courseFolder}" --name "${a.folder}"` : ""}`;

  const NM = { coursesOf, countsOf, stageOf, finished, pulledOf, currentOf, gradesOf, mean, median, FILTERS, filterWorks, pointsAfterEdits,
    uploadNumbers, FEMALE, greeting, freeLines, moodleGrade,
    CS_LEVELS, CS_MODES, CS_MAX, csDraft, csBody, csCheck, csDirty, tableRanges, MOODLE_SAMPLES, moodleSamples, localIso,
    gNum, moodleTry, ownMoodlePolicy, csConflict,
    settingsLine, gradeInfo, gradeCount, gradeChips, GRADE_INSTR, GRADE_CLAUDE, gradeBody, gradeProgress, gradeEnd,
    parseMoodleId, pullBody, pullPhase, pullProgress, pullsOf, uploadScopeOk, numList, batchNotes, sendFor, sendText, sendPct, RESUMABLE,
    gradeOff, GRADE_NO_KEY, gradeIds, sendResume, runBlock, returnOwner, pullManualCmd,
    needsPerson: hasKind, flagged: kindSet, normLabel, pointAt, stepDeduct, handedOf, marksShort, resendBody, questionOf, reviewable, BOX, sendBox, newBox, noteText, draftEdits, markItems, isChanged, reviewBody,
    subSig, gradeFor, saveBlock };
  if (typeof module === "object") module.exports = NM; else root.NM = NM;
})(this);
