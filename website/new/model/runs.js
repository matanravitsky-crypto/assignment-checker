// Who holds the pull and the return of an assignment, and why a run cannot start now.

// One run of an assignment at a time (website/app.js stageButton: state.run[A.id] disables every stage's button):
// why `stage` waits, when another stage of the same assignment runs on this computer. running: {pull, grade, upload}
const RUN_NAME = { pull: "משיכה", grade: "בדיקה", upload: "העלאה למודל" };
export function runBlock(stage, running) {
  const other = Object.keys(RUN_NAME).find((k) => k !== stage && running && running[k]);
  return other ? `רצה עכשיו ${RUN_NAME[other]} של המטלה הזו. אפשר להמשיך כשהיא תסתיים.` : "";
}
// the return of an assignment that someone else on the team took (website/app.js ownerOf, stageButton): its button
// is theirs until it is taken over ("העבר אליי"). The pull stays open to everyone
export const returnOwner = (a, me) => { const o = a && a.owners && a.owners.return; return o && o.who && o.who !== me ? o : null; };
// the pull of an assignment that someone else on the team took: shown with "העבר אליי"; mine or nobody's: null
export const pullOwner = (a, me) => { const o = a && a.owners && a.owners.pull; return o && o.who && o.who !== me ? o : null; };
