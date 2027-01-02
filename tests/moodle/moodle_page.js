// A grading page of Moodle, as much of it as the pull scripts touch (moodle/download_parts.js, console_watch.js,
// console_count.js), for running a pasted script in Node: node moodle_page.js <job.json>
//   job: { script, id, students: [{ user, participant, when (Moodle's words, "-" = did not submit) }], perPage,
//          choose: how many the person takes (null: nobody answers), opener: the site's tab is there, out: a folder }
// What the script saves is written to `out`. Prints { said: the bar's lines, told: what reached the site, asked: the
// students of each download request }.
const fs = require("fs"), path = require("path");
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf-8"));
const said = [], told = [], asked = [], SITE = "http://127.0.0.1:8765";
const print = console.log;
console.log = () => {};
const real = setTimeout;
globalThis.setTimeout = (f, ms, ...a) => real(f, Math.min(ms || 0, ms > 600000 ? 300 : 5), ...a);   // the waits, in a blink
globalThis.setInterval = ((every) => (f) => every(f, 5))(setInterval);
globalThis.window = globalThis;
globalThis.location = { pathname: "/moodle/mod/assign/view.php", search: "?id=" + job.id + "&action=grading" };
globalThis.M = { cfg: { sesskey: "k" } };
const listeners = {};
globalThis.addEventListener = (k, f) => (listeners[k] ||= new Set()).add(f);
globalThis.removeEventListener = (k, f) => listeners[k] && listeners[k].delete(f);
const say = (from, data) => [...(listeners.message || [])].forEach((f) => f({ source: from, origin: SITE, data }));
const site = { closed: false, postMessage(data, origin) {
  if (origin !== SITE) return;
  told.push(data);
  if (data.bodekCount && job.choose !== null) {
    real(() => say({}, { bodekTake: data.bodekCount, limit: 1 }), 5);                                 // another tab: not heard
    real(() => say(site, { bodekTake: "another token", limit: 1 }), 5);                               // another count: not heard
    real(() => say(site, { bodekTake: data.bodekCount, limit: job.choose }), 20);
  }
} };
globalThis.opener = job.opener === false ? null : site;
let bar = null;
globalThis.document = {
  title: "x", querySelector: () => ({ checked: true }), getElementById: (id) => (id === "bodek-pull" ? bar : null),
  body: { appendChild(e) { if (e.id === "bodek-pull") bar = e; } },
  createElement: (tag) => (tag === "a" ? { click() { saved.push([this.download, this.href]); }, remove() {} }
    : { style: {}, set textContent(t) { if (t !== said[said.length - 1]) said.push(t); } }),
};
const saved = [], blobs = new Map();
URL.createObjectURL = (b) => { const u = "blob:" + blobs.size; blobs.set(u, b); return u; };
URL.revokeObjectURL = () => {};
const el = (textContent, extra) => ({ textContent, classList: ["c5"], ...extra });
globalThis.DOMParser = class { parseFromString(text) {
  const rows = text.startsWith("page ") ? job.students.slice(Number(text.slice(5)) * job.perPage).slice(0, job.perPage) : [];
  return { querySelectorAll: (q) => (q === "table thead th" ? (rows.length ? [el("עדכון אחרון (הגשה)")] : [])
    : q === 'input[name="selectedusers"]' ? rows.map((s) => ({ value: s.user, closest: () => ({ querySelector: () => el(s.when) }) })) : []) };
} };
// a ZIP of stored files: enough for the script (the central directory) and for 7-Zip
const crcTable = [...Array(256)].map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc = (b) => { let c = ~0 >>> 0; for (const x of b) c = crcTable[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
function zip(files) {
  const out = [], dir = [];
  let at = 0;
  for (const [name, text] of files) {
    const n = Buffer.from(name), d = Buffer.from(text), h = Buffer.alloc(30), c = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(20, 4); h.writeUInt16LE(0x800, 6); h.writeUInt32LE(crc(d), 14); h.writeUInt32LE(d.length, 18); h.writeUInt32LE(d.length, 22); h.writeUInt16LE(n.length, 26);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(20, 4); c.writeUInt16LE(20, 6); c.writeUInt16LE(0x800, 8); c.writeUInt32LE(crc(d), 16); c.writeUInt32LE(d.length, 20); c.writeUInt32LE(d.length, 24); c.writeUInt16LE(n.length, 28); c.writeUInt32LE(at, 42);
    out.push(h, n, d); dir.push(c, n); at += 30 + n.length + d.length;
  }
  const size = dir.reduce((s, b) => s + b.length, 0), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10); end.writeUInt32LE(size, 12); end.writeUInt32LE(at, 16);
  return Buffer.concat([...out, ...dir, end]);
}
const answer = (url, body, type) => ({ ok: true, status: 200, url, text: async () => String(body), blob: async () => new Blob([body]),
  headers: { get: (k) => (k === "Content-Type" ? type : `attachment; filename="course-HW-${job.id}.zip"`) } });
globalThis.fetch = async (url, options) => {
  if (!options || options.method !== "POST") return answer(url, "page " + (new URLSearchParams(url.split("?")[1]).get("page") || 999), "text/html");
  const users = options.body.get("selectedusers").split(",");
  asked.push(users);
  return answer(url, zip(job.students.filter((s) => users.includes(s.user)).map((s) => [`Student_${s.participant}_assignsubmission_file/hw.pdf`, `%PDF ${s.participant} ${s.when}`])), "application/zip");
};
(0, eval)(job.script);
const began = Date.now();
(function wait() {
  const s = window.__moodleParts || {}, last = said[said.length - 1] || "";
  const over = ["saved", "error"].includes(s.state) || /מדביקים שוב|כבר נמשך|הדביקו שוב/.test(last);
  if (!over && Date.now() - began < 15000) return real(wait, 10);
  real(async () => {
    for (const [name, href] of saved) fs.writeFileSync(path.join(job.out, name), Buffer.from(await blobs.get(href).arrayBuffer()));
    print(JSON.stringify({ said, told, asked }));
    process.exit(0);
  }, 60);
})();
