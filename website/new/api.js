// The new interface's only talk to the server (the local system, dashboard/web_server.py). Same rules as website/app.js:
// the public site (Vercel) reaches the local system at 127.0.0.1:8765, the site served by the system itself uses the same address.
// Loads in Node without touching location/fetch/window: BASE is computed on first use.
(function (root) {
  const enc = encodeURIComponent;
  const q = (o) => Object.entries(o || {}).filter(([, v]) => v != null && v !== "")
    .map(([k, v]) => `${enc(k)}=${enc(v)}`).join("&");
  const withQ = (path, o) => { const s = q(o); return s ? `${path}?${s}` : path; };

  // app.js line 8: on localhost / 127.0.0.1 the same origin, otherwise the local system
  let base = null;
  const baseUrl = () => {
    if (base == null) base = ["localhost", "127.0.0.1"].includes(root.location && root.location.hostname) ? "" : "http://127.0.0.1:8765/";
    return base;
  };

  function failure(message, status, error, path) {
    return Object.assign(new Error(message), { status, error, path });
  }

  // Every call: X-Assignment-Checker + no-store, like app.js api(). A failure throws an Error with {status, error, path}:
  // status 0 = the local system did not answer; error = the server's Hebrew text ("" if none).
  function call(path, opts = {}) {
    const headers = { "Content-Type": "application/json", "X-Assignment-Checker": "1" };
    return fetch(baseUrl() + path, { cache: "no-store", ...opts, headers }).then(async (r) => {
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw failure((data && data.error) || `המערכת במחשב החזירה שגיאה ${r.status}`, r.status, (data && data.error) || "", path);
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

  const NA = {
    get BASE() { return baseUrl(); },
    describeError, haveOf, mergeState,
    health: () => call("api/health"),
    state: (have) => call(`api/state${have ? `?have=${have}` : ""}`),
    me: () => call("api/me"),
    setMe: (name) => post("api/me", { name }),
    pages: (o) => call(`api/pages?${pagesQuery(o)}`),
    pageUrl: ({ course, assignment, number, page, v }) =>
      `${baseUrl()}api/page?${pagesQuery({ course, assignment, number })}&page=${page}${v ? `&v=${v}` : ""}`,
    review: (body) => post("api/review", body),
    gradeLog: (o) => call(`api/grade-log?${gradeLogQuery(o)}`),
    claims: (o) => call(withQ("api/claims", o)),
    claim: (body) => post("api/claims", body),
    grade: (body) => post("api/grade", body),
    gradeStop: (body) => post("api/grade/stop", body),
    gradeStatus: () => call("api/grade"),
    reviewed: (o) => call(withQ("api/new/reviewed", o)),
    setReviewed: (body) => post("api/new/reviewed", body),
    courseSettings: (courseFolder) => call(withQ("api/new/course-settings", { course: courseFolder })),
    saveCourseSettings: (courseFolder, settings) => post("api/new/course-settings", { course: courseFolder, settings }),
  };

  if (typeof module === "object") module.exports = NA; else root.NA = NA;
})(this);
