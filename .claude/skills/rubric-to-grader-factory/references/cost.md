# Cost (say it before every round)
**The cost of a work depends on the work** (measured 2026-12-02, `references/lessons.md`): about $0.02 a page, $0.40-0.70
of output, a cent a mark for the zoom pass. LA1 (14 sections, 6-8 pages) $0.5-0.65; LA3 (22 sections, 9-26 pages)
$0.75-1.4. In a round add $0.16 a work for the operator. Measure it on the first sample of every new skill and tell
the user this assignment's number, and never promise the pilot's. The grading model, its effort and the zoom's model
stay as they are: medium effort saves about 8%, Sonnet as the grader loses about one section in eight, and a cheaper
zoom misplaces boxes; change one only on the user's word, with a measured comparison.

The pilot's numbers (LA1): a work ≈ $0.64 with everything: Sonnet operator $0.17, Opus grade $0.38, zoom $0.09 (the system: $0.62). Judges ≈
50-60K tokens a work on Sonnet, ≈ $1 a round. A round of 5 works ≈ $4. It counts against the subscription of whoever
runs it. Never re-grade a whole sample for one fix.
- `bench.py run` uses the Sonnet operator by default (`--model`); without it the CLI's default, Opus, cost $1.03 a work.
- Agent graders (`brief-grade.md`) only when Claude Code cannot be signed in: ≈ 70K tokens a work, no zoom, no
  measured $, and grading step by step cost $2.10 a work.
**Measured on the LA1 pilot (5 works graded by the team, 2026-11-28/29):** agent grading $2.10 a work, one request
with an Opus operator $1.20, with a Sonnet operator $0.64-0.67; the same grades, 1 point off the team in all.

