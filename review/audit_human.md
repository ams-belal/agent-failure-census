# Human audit: 20 confirmatory episodes (cutoff 4)

Reviewer(s): Ahmed Mohamed Sayed Belal. Review date(s): 2026-12-01, 2026-12-02. Summary generated 2026-12-02 by `scripts/spot_check.py tally` from `review/human_spot_check_verdicts.csv`.

**20 of 20 episodes fit the frozen definitions** in the reviewer's judgement.

The episodes are the 20 drawn in `results/audit.md`. The review was label-blinded: answers were recorded from a packet built from the raw trajectories by `review/blind/build_packet.py`, without row IDs or recorded labels, and transcribed into the verdict file after unblinding. Method, blinding record and adjudication of each difference: `review/blind/README.md`. Per-episode verdicts: `review/human_spot_check_verdicts.csv`.

**The counts in `results/` are unchanged.** Disagreements below are recorded as found and have not been applied to any result.

| Question | agree | disagree | unsure |
|---|---|---|---|
| q1_identical_edit | 20 | 0 | 0 |
| q2_not_applied | 20 | 0 | 0 |
| q3_no_write_between | 20 | 0 | 0 |
| q4_attempt_count | 17 | 3 | 0 |
| q5_outcome_label | 19 | 1 | 0 |

## Disagreements and unsure verdicts

| # | row_id | overall | questions not agreed | detail |
|---|---|---|---|---|
| 3 | `train-00010-of-00012.parquet:1503` | fits | q4_attempt_count=disagree | Blind answer: first attempt msg 88, 13 attempts (recorded: 100, 7). msg 99 is EXECUTION TIMED OUT, which is not a not-applied marker under the frozen rule, so the record follows the rule (msgs 88-98 are a separate 6-attempt episode). The blind reading merged across the timeout without noting it; it matches post-hoc sensitivity variant T1. Record stands under the frozen rule. |
| 5 | `train-00002-of-00012.parquet:5004` | fits | q4_attempt_count=disagree | Blind answer: first attempt msg 62, 24 attempts (recorded: 64, 23). On re-check against the raw log, msg 62 is `edit 124:124`, a different line range from `edit 124:126` at msgs 64-108. Reviewer error; record correct. |
| 13 | `train-00006-of-00012.parquet:3513` | fits | q4_attempt_count=disagree | Blind answer: first attempt msg 12, 40 attempts (recorded: 20, 36). On re-check, msgs 12, 16 and 18 are a different edit (whitespace-normalised hash b39f0b) from msgs 14 and 20-90 (3a8f34), and msg 15 is a timeout. Reviewer error; record correct. |
| 20 | `train-00010-of-00012.parquet:6393` | fits | q5_outcome_label=disagree | Blind answer: outcome missed (recorded: unclear). target is True (resolved) and no applied different modification follows the episode, so the frozen order gives unclear. Reviewer misapplied the outcome rule; record correct. |

## Scope

This checks precision on a random sample of 20 of the 137 confirmatory episodes at cutoff 4. It does not measure extraction recall, and it does not test whether a guard would change task outcomes. The same 20 episodes and definitions were used by the AI-assisted audit and the independent model review, so agreement across the three checks is not independent of the definitions. The reviewer is the project owner.
