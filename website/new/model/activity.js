// The activity log of the board.

// the assignment's log (actions._activity: pulls, grade files, returns, grade edits), newest first
export const activity = (a, limit = Infinity) => ((a && a.log) || []).map((l) => ({ at: l.at, kind: l.kind, text: l.text, actor: l.actor || "" }))
  .sort((x, y) => String(y.at || "").localeCompare(String(x.at || ""))).slice(0, limit);
