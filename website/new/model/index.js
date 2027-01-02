// The logic of the page: pure functions over the server's JSON, with no DOM and no network (tests/new_ui runs them in Node).
// The screens take them all from here: import * as NM from "…/model/index.js". This list says which file each one is in;
// a function that is not listed is used only inside this folder.
export {
  countsOf, pointsOnly, POINTS_ONLY, stageOf, finished, pulledOf, currentOf, needsPerson, flagged,
} from "./assignments.js";
export {
  courseName, coursesOf, SEMESTERS, SEM_TITLE, periodsOf, yearsOf, coursesIn, slotOf, lastPulled, viewPeriod, noCourse, placeOf, openPlace, settle,
  chooseCourse, chooseAssignment, goToPeriod, pickers, periodTitle, chooseLine,
} from "./courses.js";
export { FEMALE, greeting, ROLE_NAMES, roleName, firstName, hello } from "./people.js";
export { admin, MAY, denied, sees, NO_WORKS, ACT_THING, actDenied } from "./permissions.js";
export { localIso, ltrParts, mathParts, mathIsolated } from "./text.js";
export { mathReady, lowered, fieldSelector } from "./page.js";
export { parseMoodleId, moodleIdTaken, pullBody, moodleCount, pulledText, pullChips, pullLimit, pullGoText, moodleOriginOf, countSaid, pullPhase, pullProgress,
  pullsOf, pulledBy, pullManualCmd } from "./pull.js";
export { STEPS, stepsOf, stepToOpen } from "./steps.js";
export {
  gradeLeft, usageLine, settingsLine, gradeInfo, takenBy, gradeCount, gradeChips, GRADE_INSTR, GRADE_CLAUDE, gradeBody,
  regradable, regradeBody, gradeProgress, gradeEnd, gradeOff, claudeVia, GRADE_NO_KEY, gradeIds,
} from "./grading.js";
export { GRADE_MODELS, claudeOf, claudeWith, parallelOf } from "./claude-settings.js";
export { stillWaiting } from "./connection.js";
export { READY_POLL_MS, READY_GIVE_UP_MS, readyStep } from "./ready.js";
export { runBlock, returnOwner, pullOwner } from "./runs.js";
export {
  commonMistakes, readyComments, FILTERS, filterWorks, pointsAfterEdits, pointAt, stepDeduct, handedOf, marksShort,
  resendBody, reviewable, gradedWhen, gradedSig, BOX, sendBox, newBox, noteText, draftEdits, markItems, isChanged, reviewBody, subSig,
  gradeFor, saveBlock, FIRST_FIRST, GRADE_TARGET, partialSaved, partialTitle, goneKeys, goneAssignments,
} from "./review.js";
export { newEdit, editChanged, editMoved, pendingEdits, parkEdit, newKey, draftFrom, badEdit, rebaseEdits, lostWords } from "./note-draft.js";
export { markedFrom, workPage, shareOf, toMarked, fromMarked, asList, noteSpot, markBox, moveBox, sizeBox, cropOf } from "./marked.js";
export { shortLabels, normLabel, questionOf } from "./questions.js";
export { sectionRows, nextLeft, sectionStep, sectionAt, leftLine } from "./sections.js";
export {
  firstGrade, firstDraft, halfPoint, firstCheck, firstBody, firstDirty, firstZero, courseGroups, handedSet,
  reviewHanded, courseOf,
} from "./first-grade.js";
export {
  uploadNumbers, uploadScopeOk, numList, batchLine, zipLine, batchNotes, sendFor, sendText, sendPct, RESUMABLE, sendResume, verifyAdvice,
  MOODLE_ORIGIN, RELAY_PATH, relayAsk, gradesOnlyText, gradesOnly,
} from "./upload.js";
export { statsOf, statsTiles, histBars, topMistakes, gradesOf, mean, median } from "./statistics.js";
export { noGrade, LEVELS, levelOf, levelPoints, noteLevel, NOTE_LEVELS, okSections } from "./levels.js";
export { activity } from "./activity.js";
export { offlineBox, syncLines, syncTitle, syncWarn } from "./sync.js";
export { integrityOf, INTEGRITY_LEVEL } from "./integrity.js";
export { COPY_KIND, copyingView } from "./copying.js";
export {
  KEY_ACCEPT, KEY_REMOVE_CONFIRM, keyQuestions, questionsToPick, keyDraft, keyMissing, keyHint, b64, keyPoints, keyBody, keyDirty,
} from "./official-key.js";
export { REF_FIELDS, REF_TITLES, refRows, refField } from "./wording.js";
export {
  freeLines, NO_GRADES_LINE, feedbackOnly, gradedBefore, CS_LEVELS, CS_MODES, CS_MAX, csDraft, csBody, csCheck,
  csDirty, csConflict,
} from "./course-settings.js";
export { moodleGrade, tableRanges, MOODLE_SAMPLES, moodleSamples, gNum, moodleTry, ownMoodlePolicy } from "./moodle-grade.js";
export { UND_KIND, understandRows, applySetting, settingIn } from "./understand.js";
export {
  addInit, addCheck, addBody, addResolve, addSettle, addLanding, addToast, EDIT_NOT_ADMIN, editInit, editRows,
  editCheck, editBodies, editSummary,
} from "./course-edit.js";
export {
  labelsOf, detailsDraft, pointsLocked, POINTS_KEY, POINTS_TABLE, detailsQuestions, detailsCheck, detailsBody,
  detailsDirty, detailsSendsPoints, parsePages, materialsReady, confirmSettled,
} from "./details.js";
export {
  accManages, accToggled, ACC_OFFERED, ACC_ROLE_TEXT, ACC_ACTIONS, accPeople, accCard, accBody, accCourseClick,
  accRoleAsks, accAsk, accAddBody, accCourseBody, accLogRole,
} from "./access.js";
export { rubricPhase, rubricSteps, deliveredFile, startItems, lockAgeMinutes, lockLine } from "./rubric/steps.js";
export {
  buildDefaultY, buildChips, buildY, buildCost, buildCostLine, buildAsk, jobLine, interruptedWhy, buildLeftLine,
  resumeAsk,
} from "./rubric/build.js";
export {
  IMPORT_ACCEPT, IMPORT_MAX, REIMPORT_LINE, noRound, importCheck, importTokens, importCostLine, importAsk, importRows, importWritesLine,
} from "./rubric/import.js";
export { TILE_TEXT, PICK_SHOWS, tileKind, pickTiles, pickedIds, pickTyped } from "./grade-pick.js";
export { GUIDE_LEVELS, guideDirty, guideBody, guideSaved } from "./rubric/guidance.js";
export {
  dilemmaCounts, dilemmaBlock, dilemmaAnswers, hasDefault, scopeLabel, sourceLabel, dilemmaDecision, pointsAsk, dilemmaSeen,
} from "./rubric/dilemmas.js";
export { SAMPLE_COST, samplesAsk, sampleRows, sampleMarks, sampleRunState, samplesSeenLine } from "./rubric/samples.js";
export { ERROR_TYPES, strictOf, setRegular, withPoints, tableTotals, tableWarnings } from "./rubric/table.js";
export { SYNCING_LINE, discardAsk, approveGates } from "./rubric/approve.js";
export {
  pendingAdd, pendingFor, pendingAfterSend, REMARK_MAX, ROUND_COST, remarkSource, remarkCheck, remarkWhere,
  remarkBody, teachBody, patchLine, patchesLeft, roundAsk, voicesText,
} from "./rubric/remarks.js";
export {
  publishLabel, publishAsk, SKILL_AT_APPROVAL, skillsBehindLine, skillLine, skillChange, publishNote, skillFailure,
  SKILL_FIRST,
} from "./rubric/skill.js";
export { proposalLine, learnedMay, WAITING_FOR_MANAGER } from "./rubric/learned.js";
export { CALIBRATE_COST, calibrationState, calibrationLine, calibrationUncounted, calibrateAsk } from "./rubric/calibration.js";
export {
  staleIds, staleNeeds, staleKeep, staleHolders, staleLine, staleCost, staleAsk, STALE_UNKNOWN, STALE_FALLBACK_USD,
} from "./rubric/stale.js";
export { texLine, texBusy, TEX_INSTALL_ASK } from "./rubric/tex.js";
