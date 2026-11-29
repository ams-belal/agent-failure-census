# Adjudication of the independent review (29 Nov 2026)

**What this is.** A model-assisted adjudication of `review/gemini_independent_review.md`
(Gemini, verdict REVIEW REQUIRED). It was carried out by Claude (Anthropic), the
same model family that wrote the extractor and the first AI-assisted audit, so it
is **not independent of that audit**. It is **not human verification**. No human
verification of the 20 episodes has been performed; by the owner's decision of
29 Nov 2026 it is not a publication gate, and its absence is disclosed in the README.

**What was not changed.** Frozen definitions, `src/`, `data/` and all pipeline
outputs in `results/` are unchanged. One sentence in `results/audit_ai_assisted.md`
was corrected, with a visible correction note. Alternative definitions are reported
only as **post-hoc sensitivity analyses** in `sensitivity/`, run on the existing
confirmatory sample. They are not confirmatory experiments.

**How it was checked.** The 12 pinned shards were checked against
`scripts/shards.sha256` (12/12 OK). `sensitivity/run_sensitivity.py` re-runs the
unmodified extractor; its frozen baseline reproduces `results/episodes_confirmatory.jsonl`
and `results/waste_summary.json` exactly before any variant is reported.

## 1. Findings and decisions

| # | Gemini finding | Decision | Action |
|---|---|---|---|
| 1 | #03: `EXECUTION TIMED OUT` at msg 99 splits one 13-attempt loop into two episodes | **Upheld, with qualification.** The split is a faithful application of the frozen rule (a timeout is not a listed not-applied marker). Whether it double-counts depends on reading the timeout as "not applied", which the visible evidence supports but does not prove. Same pattern found in one other k≥4 episode. | Disclose; sensitivity variants T1, T2 |
| 2 | Whitespace normalisation merges edits that differ in Python indentation (#15, #16, #17) | **Upheld.** Across the full sample, 16 of 137 episodes are affected, not 15% (the audit sample's rate). | Disclose; sensitivity variants W1, W2 |
| 3 | 19 of 20 audit episodes end on a final attempt with no observation | **Upheld; no change.** Counting it follows the frozen rule and is already documented in `results/comparison.md`. | None |
| 4 | `results/audit_ai_assisted.md` says every last attempt was unobserved, which is false for #18; the audit scanned forward only | **Upheld.** | Corrected with a visible note |
| 5 | #12 was rejected because the linter crashed, not because of a syntax error | **Upheld; no change to counts.** It counts under the frozen rule because the editor reported "not applied". 1 of 137 k≥4 episodes. | Disclose |
| 6 | The review sheet showed "yes" for attempts that differ only in indentation | **Upheld.** | `scripts/spot_check.py` now shows a byte-identity column, the verbatim text of any attempt that is not byte-identical, and a boundary warning when the preceding identical edit ended on an unrecognised observation |
| 7 | The confirmatory pass at k = 4 is robust | **Confirmed.** All 9 variants pass all four criteria. | None |

## 2. Episode 03 timeout boundary

`train-00010-of-00012.parquet:1503` (`linkedin__shiv-94`), messages 88–112, raw trajectory.

**Confirmed from the log**
- Messages 88, 90, …, 112 are 13 consecutive edits on `/shiv/setup.py`. They are byte-identical (`edit 101:102`), with no other action between them.
- Observations 89–97 and 101–111 are editor rejections at the syntax-check stage, each containing "Your changes have NOT been applied" and "DO NOT re-run…". Observation 99 is only `EXECUTION TIMED OUT` plus the prompt. It says nothing about whether the edit was written or rolled back.
- Observation 101 is byte-identical to observation 97. Its "original code before your edit" section shows `/shiv/setup.py (138 lines total)` and lines 96–107. These include the edited lines 101–102 in their original form. If the timed-out edit had been applied and left in place, the file would have 144 lines and lines 104–108 would show the inserted `entry_points` block.

**Inferred, not shown**
- That lines 1–95 and 108–138 were also unchanged. The edit only targets 101–102, and the total line count is unchanged, but those lines are not displayed. Off-log file state cannot be observed.

**Other instances in the confirmatory sample** (`sensitivity/outputs/timeout_instances.csv`)
- 33 edit observations in the 2,000 runs are execution timeouts.
- 3 have the boundary pattern: the same edit was rejected immediately before the timeout and repeated immediately after it. All 3 pass the visible-evidence gate (same original-code window and line count before and after, no write in between).
  - `train-00010-of-00012.parquet:1503` (#03): frozen 6 + 7 attempts, merged 13
  - `train-00004-of-00012.parquet:1697`: frozen 5 + 8 attempts, merged 13
  - `train-00000-of-00012.parquet:1717`: frozen episode of 2 attempts; merged run still below k = 4
- Only the first two affect any k≥4 count.

**Effect of alternative timeout handling** (frozen whitespace rule)

| Timeout handling | Runs | Episodes k≥4 | Caught / missed / unclear | Missed rate | Waste turns (total) | Waste chars (total) | Deduplicated waste |
|---|---|---|---|---|---|---|---|
| T0 frozen (timeout ends the detected episode) | 121 | 137 | 1 / 132 / 4 | 132/133 = 99.2% | 2,708 | 7,476,518 | 2,426 turns / 6,779,849 chars |
| T1 timeout = not applied | 121 | 135 | 1 / 130 / 4 | 130/131 = 99.2% | 2,701 | 7,456,806 | unchanged |
| T2 not applied only if visible evidence matches | 121 | 135 | 1 / 130 / 4 | 130/131 = 99.2% | 2,701 | 7,456,806 | unchanged |

T1 and T2 give identical results because all 3 boundary instances pass the gate.
Runs, tasks and deduplicated waste are unchanged because both halves of each merged
loop are in the same run.

## 3. Whitespace normalisation sensitivity (post-hoc)

These are the definitions compared:
- **W0 (frozen):** every whitespace run becomes one space, and ends are stripped.
- **W1 (indentation kept):** leading indentation is kept exactly; other whitespace runs become one space; trailing whitespace on each line is removed; line endings are normalised.
- **W2 (exact):** the text must match exactly, after normalising line endings only.

Each row combines one whitespace rule with one timeout rule.

| Variant | Runs with a k≥4 episode | Episodes k≥4 | Tasks | Caught / missed / unclear | Missed rate (missed / caught+missed) | Waste turns total (median) | Waste chars total | Tokens est. total | Dedup. turns / chars |
|---|---|---|---|---|---|---|---|---|---|
| W0 + T0 (frozen, confirmatory) | 121 (6.05%) | 137 | 115 | 1 / 132 / 4 | 132/133 = 99.2% | 2,708 (17.5) | 7,476,518 | ≈1.87 M | 2,426 / 6,779,849 |
| W1 + T0 | 112 (5.60%) | 127 | 106 | 1 / 122 / 4 | 122/123 = 99.2% | 2,473 (17.5) | 6,719,483 | ≈1.68 M | 2,215 / 6,113,591 |
| W2 + T0 | 112 (5.60%) | 127 | 106 | 1 / 122 / 4 | 122/123 = 99.2% | 2,473 (17.5) | 6,719,483 | ≈1.68 M | 2,215 / 6,113,591 |
| W1 or W2 + T1/T2 | 112 (5.60%) | 125 | 106 | 1 / 120 / 4 | 120/121 = 99.2% | 2,466 (18.0) | 6,699,771 | ≈1.67 M | 2,215 / 6,113,591 |

Full grid: `sensitivity/outputs/summary.csv`. Episode-level changes:
`sensitivity/outputs/episode_diffs_k4.csv`.

**What the indentation difference accounts for**
- W1 and W2 give identical results, so internal whitespace (other than indentation) changes nothing.
- 16 of the 137 frozen episodes contain attempts that are not byte-identical (`sensitivity/outputs/whitespace_difference_kinds.csv`). In 15 the difference is leading indentation only; in 1 (`train-00005-of-00012.parquet:3112`) it also involves line breaks or blank lines.
- With exact comparison, those 16 episodes change as follows:
  - 12 no longer qualify;
  - 2 split into two qualifying episodes (`…00004…:589`, and `…00006…:163` = audit #17);
  - 2 shorten, with their fourth attempt moving later (`…00003…:3583`, and `…00010…:5815` = audit #16).
- Net effect: −10 episodes, −9 runs, −235 logged turns. Outcomes are unchanged: every affected episode was and remains `missed`.
- Audit #15 (`…00002…:3101`) is one of the 12 that no longer qualify. Its longest byte-identical run is 2 attempts.

**Is the primary finding supportable?** Yes, as a frozen-definition result with a
disclosed range. In every variant, roughly 6% of runs contain the loop (5.6–6.1%),
and over 99% of such episodes with a caught or missed outcome are in runs that ended
unresolved. The exact counts depend on the definition: 125–137 episodes and
112–121 runs. The confirmatory pass verdict holds in all 9 variants.

## 4. Reconciling the 447 rejection messages

Across the 20 audit episodes (frozen boundaries, `sensitivity/outputs/audit_sample_reconciliation.json`):

| Quantity | Count |
|---|---|
| Attempts | 466 |
| Attempts with an observation | 447 |
| Final attempts with no observation (run ended) | 19 |
| Observations that are editor rejections at the syntax-check stage (incl. #12, where the linter crashed) | 447 |
| Observations containing "DO NOT re-run the same failed edit command" | 447 |
| Timeouts inside audited episodes | 0 |

- The denominator for "all 447 rejection messages" is the 447 attempts that received an observation, out of 466 attempts. It is not the number of attempts.
- Not every rejection was followed by another identical attempt: in #18 the fourth attempt was rejected and the agent then took a different action. In the other 19 episodes the final attempt received no observation because the run ended.
- The #03 timeout is not among them. Under frozen boundaries it lies just before the audited episode, whose first attempt is message 100.
- If the timeout is read as not applied (T1 or T2), #03 becomes messages 88–112. The audit sample would then have 472 attempts and 453 observations, made up of 452 editor rejections at the syntax-check stage (all with "DO NOT re-run") and 1 timeout. The claim would then read "all 452 rejection messages".

## 5. Where this adjudication departs from the review

- **Timeout split.** Gemini calls the #03 split "artificial double-counting". The split is what the frozen rule specifies. It double-counts only if the timeout is read as not applied. The visible evidence supports that reading, but the log does not establish it. Reported as a sensitivity range, not as an error.
- **Indentation rate.** The audit sample's 3/20 (15%) overstates the population rate. Across the sample, 16/137 episodes (11.7%) are affected, and 12/137 (8.8%) drop out under exact comparison.
- **Timeouts outside the sample.** Gemini left these unmeasured. They are now measured: 3 boundary instances in 2,000 runs, 2 of which affect k≥4 counts.

## 6. Uncertainties and limitations

- File state that is not printed in the log cannot be verified. T2's gate relies on the displayed window and the line count.
- The effect of excluding unobserved final attempts was checked by Gemini on the 20 audit episodes only (all stay at 4 or more attempts). It was not recomputed across all 137 episodes.
- Extraction recall is still unmeasured.
- The sensitivity variants were chosen after seeing the results. They describe how much the numbers depend on definitions, and they are not tests.
- Both reviews (Gemini, and this adjudication) are model-assisted. Neither is human verification, and none was performed.

## 7. Release recommendation

**Accepted by the owner on 29 Nov 2026.** No change to the confirmatory results is needed. The README carries the disclosure changes (Finding range, the 447 denominator, three new limitations, review links). The human spot-check is optional and not a publication gate; the README states that no human verification was performed. If one is done later, use the regenerated sheet (`make spot-check-sheet`), which shows byte-identity and boundary warnings, and `make spot-check-tally`.

Public copy (posts, emails) should use wording that holds in every variant:
- "about 6% of runs";
- "99% of these loops with a known outcome were in failed runs".

Avoid quoting "132 of 133" without its definition.
