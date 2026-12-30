// Stage 4 (#review): going over the graded works and returning them to Moodle.
//   list.js            all the works of the assignment, with their filters
//   work.js            one work: its pages, the notes beside them and the grade
//   note.js            changing a note, and a note of my own
//   feedback.js        the feedback, and what was handed in
//   first.js           a first grade, for a work that has no points yet
//   draft.js           what is open on the work and not saved; every change begins with touchBase
//   save.js            the one way a work is saved (POST api/review)
//   pages.js, history.js     the page images, and the history of the grade
//   upload-window.js, upload-run.js     the return: its window, and what its buttons do
import { hooks as list } from "./list.js";
import { hooks as draft } from "./draft.js";
import { hooks as work } from "./work.js";
import { hooks as note } from "./note.js";
import { hooks as feedback } from "./feedback.js";
import { hooks as save } from "./save.js";
import { hooks as firstGrade } from "./first.js";
import { hooks as uploadRun } from "./upload-run.js";
import { hooks as uploadWindow } from "./upload-window.js";

export const hooks = [uploadWindow, uploadRun, list, draft, work, note, feedback, save, firstGrade];
