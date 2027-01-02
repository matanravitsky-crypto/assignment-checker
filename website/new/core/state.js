// The one state object of the page, S, and the selection: which year, semester, course and assignment are open.
// Everything that is drawn is drawn from S (and from what the server answered into it); nothing is kept in the DOM.
// Each part of S has one owner, named beside it: only the owner's files change it. The exceptions are the actions that
// go across screens, such as "בדוק שוב" in the review, which starts a grading run.
import * as NM from "../model/index.js";

export const S = {
  // ----- the system (core/loading.js) -----
  state: null, me: null, error: null, loading: true, reading: false, waiting: false,        // state: GET api/state; me: who this computer's person is
  health: null, healthErr: null,                            // core/health.js: GET api/health, once: does the system here pull and upload by a pasted script

  // ----- what is open (this file and place.js; NM.settle / goToPeriod) -----
  // picking: after a move to a period without what was open, nothing is chosen until the person picks; memory: the course
  // name and assignment number to come back to (#201)
  courseId: null, assignmentId: null, year: null, semester: null, picking: false, memory: null,

  // ----- the frame around the pages -----
  logicAll: false, logicOpen: {},                           // core/topbar.js: the "מה קורה כאן" boxes that are open
  oneDrive: null,                                           // core/loading.js: api/changes oneDriveConnected (false: not syncing)
  step: null,                                               // core/steps.js: the step of "בדיקת עבודות" that was open last, {aid, at}
  sync: { busy: false, box: null },                         // screens/sync.js: box = what POST api/refresh said, {lines, warn} (dismissible)
  naming: false, nameDraft: "", nameBusy: false, nameError: "", nameErrorNet: false,   // screens/gate.js: "איך קוראים לך?"

  // ----- the courses (screens/courses/) -----
  editMode: false,                                          // "הקורסים שלי" in edit mode: a "+ הוספת קורס" card and a pen on every card
  add: null,                                                // the window of "עריכת קורסים": {opts: GET api/course/options, form: NM.editInit, loading, busy, error, summary}

  // ----- the board of an assignment (screens/home/) -----
  actAll: false,                                            // the activity log: the last 10 entries, or all
  copy: { job: null, busy: false, follow: false },          // the copying check: the job of this computer (GET api/copying)
  // parts/integrity.js: GET api/integrity, one report per assignment, and the admin's fix: {aid, stage: "asking" |
  // "plan" | "busy", plan: [what would change], shownAt, error}
  integrity: [], integritySig: "[]", integ: { fix: null },

  // ----- stage 1: the pull (screens/pull/) -----
  // count: the count in Moodle going on now {aid, script, url, token, tab, found: {users, submitted, waiting, at}, at}
  // the pick open on an assignment, how many (0: all), the Moodle link typed for an empty slot, the script waiting for
  // its button, the pull running (GET api/pull) and its last report
  pull: { count: null, pick: null, taking: false, limit: 0, draft: {}, busy: false, script: null, run: null, report: null, resuming: false },

  // ----- stage 2: the rubric (screens/rubric/) -----
  // engine.js: the state of the assignment's rubric (GET api/new/rubric), read again every few seconds while a job runs.
  // tb: the table being edited (table.js); imp: the file or text being imported (import.js); y: how many works to build from
  rb: { imp: null, aid: null, data: null, error: "", loading: false, timer: null, texBusy: false, tb: null, busy: "", y: null, stopAsked: false },
  guide: {},                                                // guidance.js: assignment id -> what was typed about it and not saved yet {text?, level?, theirs?}
  dl: { aid: null, data: null, error: "", loading: false, cards: {}, block: [], editing: [], mine: null, job: null, left: false },   // dilemmas.js: the answer picked or typed in each card, the questions shown now (ids), the answered ones open again, the form of a question of mine, the last job whose questions were read, whether the step was left since
  sm: { aid: null, data: null, error: "", loading: false, open: null, text: {}, run: false },       // samples.js: the work open read only, the remark typed under each question, a run seen running
  rm: { aid: null, text: "", q: "", letter: "", off: {}, ticks: {} },                               // remarks.js: the box being typed, the open remarks unticked for the round (by id), the patches ticked per round
  ref: { open: false, aid: null, data: null, error: "", edit: {}, busy: "" },                       // wording.js: GET api/reference; the draft of each field being edited, by "label|field"
  key: {}, keyBusy: null,                                   // files.js: per assignment, the official key not saved yet (NM.keyDraft, and file: the File chosen)
  rbReport: {},                                             // index.js: assignment id -> did the person open or fold the build's summary (else the page decides)
  folds: {},                                                // index.js: any other folded part, by its data-fold: did the person open it

  // ----- stage 3: the grading (screens/grade/) -----
  // the pick ("כמה לבדוק") open on an assignment, how many, and the run of this computer (GET api/grade)
  grade: { map: null, count: 100, teamCount: 20, busy: false, aid: null, claimBusy: false, job: null, follow: false, stopping: false, error: null },
  ready: { aid: null, data: null, error: null, ask: false, msg: "", busy: false, since: 0, timer: null, gaveUp: false },   // parts/ready.js: is Claude Code ready on this computer (GET api/ready)
  rq: null,                                                 // parts/regrade.js: the manual queue, {aid, sig, queue, error, confirm} (GET api/new/regrade)
  stale: null,                                              // parts/regrade.js: the works graded with an older rubric, {aid, sig, data, error, loading, confirm, unknown} (GET api/new/rubric/stale)

  // ----- stage 4: the review (screens/review/) -----
  work: null,                                               // the one work that is open (draft.js says what it holds); null: the list
  reviewed: null,                                           // parts/works.js: "עברתי" of the assignment, and of the sections of each work (reviewedOf)
  rv: {}, pages: {}, logs: {}, logsOf: {}, histOpen: false, // per assignment: the list's filters; per work: its pages, the history of its grade
  // pages.js: how the work is shown ("student": as the student gets it, "beside": the original with the notes beside it),
  // and per work its marked pages: {sig: of the work they show, info (NM.markedFrom), loading, error}
  wkShow: "student", marked: {},
  fb: {}, hd: {},                                           // per work: feedback typed, and what was handed in, not saved yet (NM.reviewHanded)
  first: {}, firstBusy: null,                               // per work: the first grade of a work with no points yet (NM.firstDraft)
  retry: {},                                                // per work: a save that was written only partly (409), {body, before, why, updated}, to save again
  newApi: null, oldSaid: false,                             // the system here has /api/new/ (and so knows `deduct` and notes of my own): true / false / not known yet
  // the return: the window open on an assignment, the scope, the batch prepared and waiting for a yes, the upload of
  // this computer (GET api/upload), its script to paste, and how the last one ended
  up: { open: false, aid: null, scope: "all", busy: false, batch: null, grades: null, job: null, script: null, follow: false, stopping: false, ended: null, taking: false },

  // ----- the course settings (screens/course-settings/), per course folder -----
  cset: {},                                                 // parts/course-policy.js: the settings in effect (GET api/new/course-settings): null while they load, {data} or {error}
  csOwn: {},                                                // the assignments that keep their own Moodle policy (ownPolicy of the same answer)
  // the page's form: {loading} | {loadError} | {base: what was read or saved, draft: the form (NM.csDraft), busy, error:
  // a refusal, notice, conflict: what someone saved since base, adding/newText: a rule being written, editI/editText: a
  // rule being changed}; csTry: the grade typed into the Moodle preview
  csEdit: {}, csTry: 73,
  lrn: {},                                                  // rules.js: the learned-rule proposals (GET api/new/rubric/learned): {loading, hidden, proposals, texts: {id: the wording being edited}, busy: the id, error}
  // free.js: "Claude, מה הבנת?": {busy, error, rows (NM.understandRows), asked: the text Claude read}; undReady: this
  // computer's Claude Code (GET api/ready of one of the course's assignments): {loading, data, error}
  und: {}, undReady: {},

  // ----- the other pages -----
  stats: null, statsSig: "", statsErr: null,                // screens/stats.js: the statistics database (GET api/stats), once read
  // screens/details.js: GET api/new/details and api/new/material, the draft, and the 409 being asked (prompt)
  det: { aid: null, view: null, mat: null, draft: null, error: "", matError: "", loading: false, busy: false, matBusy: "", prompt: null, ack: null, sumTick: false, raw: {}, sheet: { no: "", topic: "" }, pages: "" },
};

export const courses = () => (S.state ? NM.coursesOf(S.state) : []);
// a course is chosen in the period shown, and only by the person (core/place.js)
export const course = (id = S.courseId) => courses().find((c) => c.id === id) || null;
const SEL_KEYS = ["courseId", "assignmentId", "year", "semester", "picking", "memory"];
export const sel = () => Object.fromEntries(SEL_KEYS.map((k) => [k, S[k]]));
export const setSel = (x) => { SEL_KEYS.forEach((k) => { S[k] = x[k] === undefined ? null : x[k]; }); S.picking = !!S.picking; };
export const period = () => NM.viewPeriod(S.state, sel());
export const courseAsgs = (cid = S.courseId) => (course(cid) || { assignments: [] }).assignments;
export const asg = (id) => (S.state ? S.state.assignments.find((a) => a.id === id) : null);
export const pulledOf = NM.pulledOf;  // has works in its folder
// the assignment a course is "at" (NM.currentOf: the first pulled one not finished yet, else the last pulled, else the first slot)
export const currentOf = (cid) => NM.currentOf(courseAsgs(cid));
export const cur = () => asg(S.assignmentId) || (S.picking ? null : currentOf(S.courseId));
export const shortTitle = (A) => String(A.title || "").split(" - ")[0];
export const isOpen = (A) => !!A.due && new Date(A.due) > new Date();

export const myName = () => (S.me && S.me.name) || "";
export const asgOf = (course, folder) => (S.state ? S.state.assignments.find((a) => a.courseFolder === course && a.folder === folder) : null);
