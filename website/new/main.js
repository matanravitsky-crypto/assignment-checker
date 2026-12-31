// The page starts here: every screen is registered, the listeners begin, and the first load goes out.
// Importing a file of this page does nothing by itself; this one is the only file with an effect.
import { register, each } from "./core/registry.js";
import { hooks as topbar } from "./core/topbar.js";
import { hooks as health } from "./core/health.js";
import { listen } from "./core/events.js";
import { render } from "./core/router.js";
import { load, startPolling } from "./core/loading.js";

import { hooks as choose } from "./parts/choose.js";
import { hooks as coursePolicy } from "./parts/course-policy.js";
import { hooks as integrity } from "./parts/integrity.js";
import { hooks as ready } from "./parts/ready.js";
import { hooks as regrade } from "./parts/regrade.js";
import { hooks as report } from "./parts/report.js";
import { hooks as runs } from "./parts/runs.js";

import { hooks as access } from "./screens/access.js";
import { hooks as courseSettings } from "./screens/course-settings/index.js";
import { hooks as courses } from "./screens/courses/index.js";
import { hooks as details } from "./screens/details.js";
import { hooks as gate } from "./screens/gate.js";
import { hooks as grade } from "./screens/grade/index.js";
import { hooks as home } from "./screens/home/index.js";
import { hooks as pull } from "./screens/pull/index.js";
import { hooks as review } from "./screens/review/index.js";
import { hooks as rubric } from "./screens/rubric/index.js";
import { hooks as stats } from "./screens/stats.js";
import { hooks as sync } from "./screens/sync.js";

// The order is the order in which they are asked (core/registry.js). It matters in three places: what holds the page
// (the rubric, then the course settings, then a work of the review), what Escape closes first (the course window before
// the upload window), and a click outside an open pick, which goes on to whoever owns what was clicked.
export const PAGE = [
  gate, topbar, health,
  choose, coursePolicy, integrity, ready, regrade, report, runs,
  rubric, courseSettings, access,
  courses, home, grade, pull, review, stats, details, sync,
];

export function start() {
  register(...PAGE);
  each("start");
  listen();
  render();
  load();
  startPolling();
}
if (typeof document !== "undefined") start();               // in Node (tests/new_ui) the page is imported and not started