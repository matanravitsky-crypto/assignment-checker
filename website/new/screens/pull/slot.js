// Stage 1 (#pull): the Moodle link of an assignment that was not pulled yet, as the person typed it.
import * as NM from "../../model/index.js";
import { $ } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { S } from "../../core/state.js";
import { toast } from "../../core/toast.js";

// an empty slot: its first pull needs the Moodle link (website/app.js draftMoodleId). undefined: not given yet
export function draftMoodleId(A) {
  const moodleId = A.empty ? NM.parseMoodleId(S.pull.draft[A.id]) : null;
  if (A.empty && !moodleId) {
    toast("קודם מדביקים את הקישור למטלה במודל (או את המספר שאחרי id=), ואז מושכים.", ICON.warn);
    setTimeout(() => $("#moodle-id")?.focus(), 50);
    return undefined;
  }
  const taken = A.empty && NM.moodleIdTaken((S.state || {}).assignments, A, moodleId);
  if (taken) {
    toast(`המספר ${moodleId} כבר שייך ל${taken.title}. מעתיקים את הקישור מהעמוד של ${A.title} במודל.`, ICON.warn);
    setTimeout(() => $("#moodle-id")?.focus(), 50);
    return undefined;
  }
  return moodleId;
}
