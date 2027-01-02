// The new interface's only talk to the server (the local system, dashboard/web_server.py). Same rules as website/app.js:
// the public site (Vercel) reaches the local system at 127.0.0.1:8765, a page served by the system itself asks its own
// server, from the root ("/api/...": this page is at /new/, so a relative "api/..." would be /new/api/..., a 404).
// Loads in Node without touching location/fetch/window: BASE is computed on first use (baseFor is tested in Node).
const enc = encodeURIComponent;
const q = (o) => Object.entries(o || {}).filter(([, v]) => v != null && v !== "")
  .map(([k, v]) => `${enc(k)}=${enc(v)}`).join("&");
const withQ = (path, o) => { const s = q(o); return s ? `${path}?${s}` : path; };

// The local system at 127.0.0.1:8765 only from the public site, the one origin the server lets in (SITE_ORIGINS in
// dashboard/web_server.py: exactly https://bodek-hacham.vercel.app, not Vercel's preview hosts). Anywhere else, the
// server that served this page, from its root: localhost / 127.0.0.1 (the system, or the test server on 8766), and any
// other host too, so a page served elsewhere (a LAN address, a preview, an about:srcdoc frame) never reaches the
// system on 8765. loc is anything with a hostname (location, a URL)
const SITE_HOST = "bodek-hacham.vercel.app";
const baseFor = (loc) => (loc && loc.hostname === SITE_HOST ? "http://127.0.0.1:8765/" : "/");
let base = null;
const baseUrl = () => {
  if (base == null) base = baseFor(globalThis.location);
  return base;
};

// Sign-in (website/auth.js, window.BodekAuth, loaded before this file): every call carries the session key in its
// header, and every URL the browser fetches by itself (a page image, a file) carries it in its address, as the current
// site does (website/app.js api, fileUrl, pageUrl). A 401 with signIn (the session ended, or the person was taken
// off the list) brings back the sign-in screen. Without auth.js (Node), or on a system with no permissions list,
// nothing is added. Read at each use, never kept
const auth = () => globalThis.BodekAuth || null;
const authHeaders = () => { const a = auth(); return (a && a.headers && a.headers()) || {}; };
const withKey = (url) => { const a = auth(); return a && a.withKey ? a.withKey(url) : url; };

function failure(message, status, error, path, data) {
  return Object.assign(new Error(message), { status, error, path, data: data || {} });
}

// Every call: X-Assignment-Checker + no-store + the session key, like app.js api(). A failure throws an Error with
// {status, error, path, data}: status 0 = the local system did not answer; error = the server's Hebrew text ("" if
// none); data = its whole answer (a 409 of api/review says which places were written: updated, failed; a 503 of a
// damaged permissions list has locked, and its text says so).
function call(path, opts = {}) {
  const headers = { "Content-Type": "application/json", "X-Assignment-Checker": "1", ...authHeaders() };
  return fetch(baseUrl() + path, { cache: "no-store", ...opts, headers }).then(async (r) => {
    const data = await r.json().catch(() => ({}));
    if (r.status === 401 && data && data.signIn) { const a = auth(); if (a && a.expired) a.expired(); }
    if (!r.ok) throw failure((data && data.error) || `המערכת במחשב החזירה שגיאה ${r.status}`, r.status, (data && data.error) || "", path, data);
    return data;
  }, () => { throw failure("אין חיבור למערכת במחשב", 0, "", path); });
}
const post = (path, body) => call(path, { method: "POST", body: JSON.stringify(body || {}) });

// What to tell a person: the cases the new screens must word the same way everywhere.
function describeError(e) {
  const status = e && e.status, p = String((e && e.path) || "");
  if (status === 0) return "המערכת במחשב הזה לא עונה";
  if (status === 404 && /^\/?api\/new\//.test(p)) return "צריך עדכון של המערכת במחשב הזה";
  return (e && e.error) || "משהו השתבש";
}

// have for GET api/state: the assignments we hold, "id:sig,id:sig" (like loadLocal in app.js)
const haveOf = (state) => ((state && state.assignments) || []).filter((a) => a.sig).map((a) => `${a.id}:${a.sig}`).join(",");

// An unchanged assignment comes back as a stub {id, sig, same:true}: swap in the one we hold (none held: drop it).
function mergeState(prev, next) {
  const held = new Map(((prev && prev.assignments) || []).map((a) => [a.id, a]));
  const assignments = ((next && next.assignments) || []).map((a) => (a.same ? held.get(a.id) : a)).filter(Boolean);
  return { ...next, assignments };
}

const pagesQuery = ({ course, assignment, number }) => `course=${enc(course)}&assignment=${enc(assignment)}&number=${number}`;
const gradeLogQuery = (o) => `course=${enc(o.course)}&assignment=${enc(o.assignment)}&number=${o.number}`;

export const NA = {
  get BASE() { return baseUrl(); },
  baseFor, describeError, haveOf, mergeState,
  health: () => call("api/health"),
  // my name comes with the state ({me: {name, set}}, as the current site reads it); the server has no GET api/me
  state: (have) => call(`api/state${have ? `?have=${have}` : ""}`),
  changes: () => call("api/changes"),  // {sig, version}: poll it, reload the state when sig changes
  setMe: (name) => post("api/me", { name }),
  // ahead: a work warmed up before it is opened (the next ones in the list): the server draws its pages after the shown one's
  pages: (o) => call(`api/pages?${pagesQuery(o)}${o.ahead ? "&ahead=1" : ""}`),
  // an <img> asks for it by itself: the session key goes in the address (BodekAuth.withKey)
  pageUrl: ({ course, assignment, number, page, v }) =>
    withKey(`${baseUrl()}api/page?${pagesQuery({ course, assignment, number })}&page=${page}${v ? `&v=${v}` : ""}`),
  // the same work as the student gets it: its marked PDF, and where every note stands on it (dashboard/new_marked.py)
  marked: (o) => call(`api/new/marked?${pagesQuery(o)}${o.ahead ? "&ahead=1" : ""}`),
  markedUrl: ({ course, assignment, number, page, v }) =>
    withKey(`${baseUrl()}api/new/marked-page?${pagesQuery({ course, assignment, number })}&page=${page}&v=${v}`),
  review: (body) => post("api/review", body),
  // a file of the shared folder by its path from the data root (a rubric PDF, a file of the official key), as the
  // current site links it (website/app.js rubricFilePanel, officialKeyPanel), with the session key in the address
  fileUrl: (p) => withKey(`${baseUrl()}api/file?path=${enc(p)}`),
  // the lecturer's official key (the new pages only take one out): body = NM.keyOut
  officialKey: (body) => post("api/official-key", body),
  gradeLog: (o) => call(`api/grade-log?${gradeLogQuery(o)}`),
  claims: (o) => call(withQ("api/claims", o)),
  claim: (body) => post("api/claims", body),
  grade: (body) => post("api/grade", body),
  gradeStop: (body) => post("api/grade/stop", body),
  gradeStatus: () => call("api/grade"),
  // the pull and the upload by a pasted script, as the current site does them (website/app.js startPullFlow,
  // runLocalPull, prepareLocalSend, startLocalSend). POST api/pull with {byScript} answers only when the pull ends:
  // GET api/pull says meanwhile how far it is. {cancel} ends the wait for the paste
  pullStatus: () => call("api/pull"),
  pull: (body) => post("api/pull", body),
  moodleCount: (body) => post("api/new/moodle-count", body),   // {script, origin}: the script that counts in Moodle; {count}: what it found
  pullCancel: () => post("api/pull", { cancel: true }),
  uploadStatus: () => call("api/upload"),
  raw: (path, opts) => call(path, opts),  // for the shared upload window (website/upload-window.js)
  uploadPrepare: (body) => post("api/upload/prepare", body),
  uploadStart: (body) => post("api/upload/start", body),  // only after a person's yes on the prepared batch
  // only the check against Moodle, no upload (reads only): 202 with the script to paste, as uploadStart with byScript
  verifyStart: (A) => post("api/upload/verify/start", { course: A.courseFolder, assignment: A.folder }),
  uploadStop: () => post("api/upload/stop", {}),
  // grades only, when every marked work is already in Moodle (website/app.js prepareLocalGrades, startLocalGrades):
  // how many wait, then the start, after the person's yes; with byScript the answer has the script to paste
  grades: (courseFolder, folder) => call(`api/grades?course=${encodeURIComponent(courseFolder)}&assignment=${encodeURIComponent(folder)}`),
  gradesStart: (body) => post("api/grades/start", body),
  // one question of the upload script in Moodle's tab, passed on as the current site passes it (website/app.js, the
  // "message" listener): GET or POST to api/upload/script/<path>, text/plain, no session key and no
  // X-Assignment-Checker (the run's token in the path is its key). Never throws: {ok, status, body: ArrayBuffer}
  scriptRelay: async (path, isPost, body) => {
    const out = { ok: false, status: 0 };
    try {
      const r = await fetch(baseUrl() + "api/upload/script/" + path, { method: isPost ? "POST" : "GET", cache: "no-store",
        ...(isPost ? { body, headers: { "Content-Type": "text/plain" } } : {}) });
      out.ok = r.ok;
      out.status = r.status;
      out.body = await r.arrayBuffer();
    } catch (e) { /* the system did not answer: the script asks again */ }
    return out;
  },
  // this computer's Claude Code (actions.readiness; website/app.js readyUrl, startReadyInstall, startReadyLogin). Never
  // the Chrome check (it runs Claude in Chrome): /new never asks for it
  ready: (A) => call(`api/ready?course=${enc(A.courseFolder)}&assignment=${enc(A.folder)}`),
  claudeInstall: () => post("api/claude/install", {}),  // only after a person's yes
  claudeLogin: (restart) => post("api/claude/login", { restart: !!restart }),
  // the copying check (no Claude): POST starts it (202, or 409 when one runs), GET says how far it is: {running, done, total, summary, error, course, assignment}
  copyingStart: (A) => post("api/copying", { course: A.courseFolder, assignment: A.folder }),
  copyingStatus: () => call("api/copying"),
  // take (or release) the pull or the return of an assignment: {course, assignment, stage: "pull"|"return", take}
  task: (body) => post("api/tasks", body),
  reviewed: (o) => call(withQ("api/new/reviewed", o)),
  setReviewed: (body) => post("api/new/reviewed", body),
  // some sections of one work: {course, assignment, number, sections: [labels], seen}. The answer: what `reviewed` gives
  markSections: (body) => post("api/new/reviewed-sections", body),
  // the manual queue of an assignment, {queue: [numbers]}, and a new check of some works (the grade body plus ids; 202, the run is then followed with gradeStatus)
  // the unapproved works graded with an older rubric and what one work costs (GET, reads only: the regrade itself is `regrade`, after a yes)
  rubricStale: (a, model) => call(withQ("api/new/rubric/stale", { course: a.courseFolder, assignment: a.folder, model: model || "" })),
  regradeQueue: (a) => call(withQ("api/new/regrade", { course: a.courseFolder, assignment: a.folder })),
  regrade: (body) => post("api/new/regrade", body),
  // the wording of the questions and solutions the manual review prints (report.reference): GET → {questions: [{label, question,
  // final, solution(s), edits}]}; POST saves the team's wording of one field of one question, text "" gives the lecturer's back
  // the rubric engine's state of an assignment (dashboard/new_rubric.py): materials, the delivered file, the draft, the run lock, this computer's job, the work folder
  rubric: (A) => call(withQ("api/new/rubric", { course: A.courseFolder, assignment: A.folder })),
  // the table editor, reopening and approve (rubric/edit.py): the draft's table with its checks, the PDF link and the points grading uses now;
  // the save builds the PDF in the same request (it can take a minute); open = a draft from the approved rubric; approve answers 409 with
  // {pointsChange: {count, now, new}} until it is sent again with confirmPoints = count, then 202 and a job; discard throws the draft away
  rubricTable: (A) => call(withQ("api/new/rubric/table", { course: A.courseFolder, assignment: A.folder })),
  saveTable: (A, rubric) => post("api/new/rubric/table", { course: A.courseFolder, assignment: A.folder, rubric }),
  renderTable: (A) => post("api/new/rubric/render", { course: A.courseFolder, assignment: A.folder }),
  openDraft: (A) => post("api/new/rubric/open", { course: A.courseFolder, assignment: A.folder }),
  setStep: (A, step) => post("api/new/rubric/step", { course: A.courseFolder, assignment: A.folder, step }),
  // build the assignment's grading skill again from the delivered rubric (202 {job}, followed through `rubric`; its `skill` says when it is behind)
  publish: (A) => post("api/new/rubric/publish", { course: A.courseFolder, assignment: A.folder }),
  approve: (A, confirmPoints) => post("api/new/rubric/approve", { course: A.courseFolder, assignment: A.folder, ...(confirmPoints != null ? { confirmPoints } : {}) }),
  // a build from y works on this computer (202 {job}, followed through `rubric`; it goes on to the first round of 5 works). Only after the person's yes: the call
  // always carries confirm: true, so a caller cannot skip it by accident. Resume = the same call with the draft's own y. stop: {stopped}
  rubricBuild: (A, y) => post("api/new/rubric/build", { course: A.courseFolder, assignment: A.folder, y, confirm: true }),
  // an existing rubric brought in (rubric/importing.py): the file (base64) after the person's yes (202 {job}, followed through `rubric`; the
  // server answers 400 without confirm: true), `restart` sets an existing draft aside; import-text saves the edited Rubric.md and answers the
  // review (the points against the details, unmatched, problems)
  importRubric: (A, name, data, restart) => post("api/new/rubric/import", { course: A.courseFolder, assignment: A.folder, name, data, confirm: true, ...(restart ? { restart: true } : {}) }),
  importText: (A, markdown) => post("api/new/rubric/import-text", { course: A.courseFolder, assignment: A.folder, markdown }),
  // what the team writes about the assignment in its own words (dashboard/new_guidance.py): body = NM.guideBody → {guidance, skill: "building" | "later" | ""};
  // 409 {guidance} = someone else saved since this page read it, and nothing was written
  saveGuidance: (body) => post("api/new/rubric/guidance", body),
  rubricStop: (A) => post("api/new/rubric/stop", { course: A.courseFolder, assignment: A.folder }),
  discard: (A) => post("api/new/rubric/discard", { course: A.courseFolder, assignment: A.folder, yes: true }),
  // the dilemmas of the draft (rubric/dilemmas.py): GET → {items, open, decided}; each POST answers the same list (and `item`, the one
  // decided or added): decide a dilemma (scope section | assignment | course), add one of my own, or remove a record
  dilemmas: (A) => call(withQ("api/new/rubric/dilemmas", { course: A.courseFolder, assignment: A.folder })),
  decideDilemma: (A, id, text, scope) => post("api/new/rubric/dilemmas", { course: A.courseFolder, assignment: A.folder, action: "decide", id, text, scope }),
  addDilemma: (A, q, text) => post("api/new/rubric/dilemmas", { course: A.courseFolder, assignment: A.folder, action: "add", q, text }),
  removeDilemma: (A, id) => post("api/new/rubric/dilemmas", { course: A.courseFolder, assignment: A.folder, action: "remove", id }),
  // remarks on the rubric (rubric/remarks.py; POST remark is `can:review`): body = NM.remarkBody (text, number?, q?, letter?, source) → {remark, remarks}
  // (400 an empty or long text, 409 while another computer builds); a round (202 {job}, followed through `rubric`) only after the
  // person's yes, since it spends their Claude subscription; the ticked patches of a round go into the draft ({lines, round, rounds}, 409 when one
  // no longer fits the table)
  addRemark: (body) => post("api/new/rubric/remark", body),
  // why a note of the system is not good (rubric/taught.py): body = NM.teachBody → {taught}; it waits as a proposal for a rule of the course
  teach: ({ to, text, ...body }) => post("api/new/rubric/note-why", { ...body, why: text }),
  removeRemark: (A, id) => post("api/new/rubric/remark-remove", { course: A.courseFolder, assignment: A.folder, id }),
  rubricRound: (A, ids) => post("api/new/rubric/round", { course: A.courseFolder, assignment: A.folder, ids, confirm: true }),
  acceptPatches: (A, round, accept) => post("api/new/rubric/patches", { course: A.courseFolder, assignment: A.folder, round, accept }),
  // "עוד 10 שאלות" on the open draft (rubric/questions.py; 202 {job}, followed through `rubric`): the button says what it costs
  rubricQuestions: (A) => post("api/new/rubric/questions", { course: A.courseFolder, assignment: A.folder, confirm: true }),
  // five sample works graded by the draft (rubric/samples.py): GET → {count, numbers, at, by, failed, stopped, older, next, cost, results}
  // (by work number only); the run (202 {job}, followed through `rubric`) only after the person's yes, with `numbers` only when given
  samples: (A) => call(withQ("api/new/rubric/samples", { course: A.courseFolder, assignment: A.folder })),
  rubricSamples: (A, numbers) => post("api/new/rubric/samples", { course: A.courseFolder, assignment: A.folder, confirm: true, ...(numbers && numbers.length ? { numbers } : {}) }),
  // the next round of 5 works: a committee round on the open remarks `ids`, all its changes into the draft, then the works (202 {job})
  rubricNext: (A, ids) => post("api/new/rubric/next", { course: A.courseFolder, assignment: A.folder, ids, confirm: true }),
  // a calibration round of the approved rubric from the works graded by it (rubric/calibration.py; 202 {job}, followed through `rubric`; its
  // patches and questions come to the dilemma screen); only after the person's yes: the call always carries confirm: true
  rubricCalibrate: (A) => post("api/new/rubric/calibrate", { course: A.courseFolder, assignment: A.folder, confirm: true }),
  // MiKTeX on this computer (dashboard/new_rubric.py): its state with the install and check jobs; the check starts a real build of a tiny
  // rubric (202); the install only after a person's yes (the server answers 400 without {yes: true}) and takes minutes (202)
  tex: () => call("api/new/tex"),
  texCheck: () => post("api/new/tex/check", {}),
  texInstall: () => post("api/new/tex/install", { yes: true }),
  // the assignment's details (questions, rules, max grade, points) and its exercise sheet and official solution (dashboard/new_details.py,
  // new_material.py). The saves answer with the new view; a refusal is a 400 / 409 with its text, and a 409 may carry {needsAck} or {needsSumAck, sum, maxGrade}
  details: (A) => call(withQ("api/new/details", { course: A.courseFolder, assignment: A.folder })),
  saveDetails: (body) => post("api/new/details", body),
  material: (A) => call(withQ("api/new/material", { course: A.courseFolder, assignment: A.folder })),
  uploadMaterial: (body) => post("api/new/material", body),  // {course, assignment, kind: "sheet"|"solution", fileName, data (base64), sheet?, topic?, pages?}
  courseSettings: (courseFolder) => call(withQ("api/new/course-settings", { course: courseFolder })),
  saveCourseSettings: (courseFolder, settings) => post("api/new/course-settings", { course: courseFolder, settings }),
  // the course's learned-rule proposals (rubric/learned.py): {proposals}; accept (text) or dismiss, a course manager's: {proposals, settings?, skillsBehind?}
  learned: (courseFolder) => call(withQ("api/new/rubric/learned", { course: courseFolder })),
  learnedAct: (courseFolder, id, action, text) => post("api/new/rubric/learned", { course: courseFolder, id, action, ...(action === "accept" ? { text } : {}) }),
  // "Claude, מה הבנת?": this computer's Claude reads the free text (saved or not) and says what each line is
  // (dashboard/new_understand.py, {items}); nothing is saved by asking. 422: Claude is not ready, with its Hebrew message
  understand: (courseFolder, text) => post("api/new/course-settings/understand", { course: courseFolder, text }),
  // the "הרשאות" page, as website/access.js calls them: the list (GET api/access), one change of it (POST api/access,
  // NM.accBody / accAddBody), a new course (POST api/courses, the admin). Each answers with the list as it is now
  access: () => call("api/access"),
  accessChange: (body) => post("api/access", body),
  newCourse: (body) => post("api/courses", body),
  // "הוספה" (ADMIN): what the dialog offers (years, courses with their assignments per period), and a year, a course or
  // more assignments: {year, semester, name, title, count, start?} → {course, created, createdCourse, count}
  courseOptions: () => call("api/course/options"),
  addCourse: (body) => post("api/course", body),
  // "סנכרון": the whole folder read again, {state, sig, onedrive, at}; the state merges with NA.mergeState as api/state's does
  refresh: () => post("api/refresh", {}),
  // open a folder of the assignment in the file explorer of this computer: which = "assignment" | "inbox" (Downloads) | "upload"
  openFolder: (A, which) => post("api/open", { course: A.courseFolder, assignment: A.folder, which }),
  // the integrity check (datastore.doctor), one report per assignment; the fix is the admin's, and dryRun only says what would change
  integrity: () => call("api/integrity"),
  // the statistics database (stats/): one entry per assignment of every semester, numbers only
  stats: () => call("api/stats"),
  // what website/report.js (the lecturers' report dialog, unchanged) asks of its page: api(path) is a GET that resolves to
  // the parsed answer, as the current site's api() does; the dialog posts to base + path by itself
  reportCtx: (A) => ({ api: (path) => call(path), get base() { return baseUrl(); }, course: A.courseFolder, assignment: A.folder, title: A.title }),
  integrityFix: (A, dryRun) => post("api/integrity/fix", { course: A.courseFolder, assignment: A.folder, dryRun: !!dryRun }),
};
