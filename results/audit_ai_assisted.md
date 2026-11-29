# AI-assisted audit: 20 confirmatory episodes (cutoff 4)

> **Correction, 29 Nov 2026.** Point 4 below originally said that the last attempt in every run received no observation. That is false for #18, whose fourth attempt (message 18) received a rejection (message 19); the per-episode table already showed `rejected_obs=4` for #18. The corrected wording is in point 4. Two limitations of this audit, found by a later independent model-assisted review (`review/gemini_independent_review.md`) and adjudicated in `review/adjudication.md`: the script scanned forward from each recorded first attempt only, so it did not see that #03's run is preceded by identical attempts separated by an `EXECUTION TIMED OUT` observation; and it compared commands after whitespace normalisation only, so it did not report that #15, #16 and #17 repeat commands that differ in leading indentation. Neither changes a verdict under the frozen definitions. On the "additional finding" below: the 447 are editor rejections at the syntax-check stage (in #12 that stage failed because the linter crashed), and not every rejection was followed by another attempt (in #18 the fourth rejection was followed by a different action). The verdicts and counts below are otherwise unchanged.

**This is an AI-assisted check, not human review.** It was run by Claude (Anthropic), a different agent from the one that wrote the extractor, using an independent script (`scripts/audit_ai_assisted.py`) that reads the raw trajectories at the pinned revision. It does not import the repo's extraction code.

## Result

**20 of 20 episodes fit the frozen definitions.** For each episode the script checked, from the raw trajectory:

1. The task ID matches the listed task.
2. The message at the first listed index is an `edit L:M ... end_of_edit` command, and the listed number of attempts repeats it identically (whitespace-normalised, line range included).
3. The open file before the first attempt, and in every rejection observation, is the listed target file.
4. Every attempt that received an observation was rejected ("Your changes have NOT been applied"). In 19 of the 20 runs the last attempt received no observation because the run hit the context limit; in #18 all four attempts received a rejection. *(Corrected 29 Nov 2026; the original sentence said this held for every run.)*
5. No file-writing command appears between attempts.
6. The outcome label follows from `target`: missed episodes have `target = False`; the one unclear episode (#20) has `target = True`.

Attempt counts match the audit list exactly for all 20.

One episode (#18) was first flagged by the script because the agent ran `create test_github_api.py` at message 20. Reading the trace shows that command comes after the fourth rejected attempt, so it ends the episode rather than interrupting it. #18 fits.

## Additional finding

Across these 20 episodes there are 447 rejection observations. **All 447 contain the harness's explicit instruction: "DO NOT re-run the same failed edit command. Running it again will lead to the same error."** The agent repeated the edit anyway. This supports criterion (d)'s premise that a written instruction does not stop the loop.

## Per-episode results

| # | row_id | verdict | details |
|---|---|---|---|
| 1 | `train-00005-of-00012.parquet:1691` | fits | attempts=5 (claimed 5); rejected_obs=4; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 2 | `train-00011-of-00012.parquet:659` | fits | attempts=6 (claimed 6); rejected_obs=5; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 3 | `train-00010-of-00012.parquet:1503` | fits | attempts=7 (claimed 7); rejected_obs=6; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 4 | `train-00002-of-00012.parquet:5704` | fits | attempts=40 (claimed 40); rejected_obs=39; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 5 | `train-00002-of-00012.parquet:5004` | fits | attempts=23 (claimed 23); rejected_obs=22; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 6 | `train-00006-of-00012.parquet:5176` | fits | attempts=8 (claimed 8); rejected_obs=7; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 7 | `train-00008-of-00012.parquet:2204` | fits | attempts=24 (claimed 24); rejected_obs=23; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 8 | `train-00004-of-00012.parquet:6177` | fits | attempts=15 (claimed 15); rejected_obs=14; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 9 | `train-00003-of-00012.parquet:1787` | fits | attempts=38 (claimed 38); rejected_obs=37; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 10 | `train-00007-of-00012.parquet:3490` | fits | attempts=21 (claimed 21); rejected_obs=20; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 11 | `train-00000-of-00012.parquet:893` | fits | attempts=23 (claimed 23); rejected_obs=22; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 12 | `train-00004-of-00012.parquet:928` | fits | attempts=11 (claimed 11); rejected_obs=10; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 13 | `train-00006-of-00012.parquet:3513` | fits | attempts=36 (claimed 36); rejected_obs=35; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 14 | `train-00010-of-00012.parquet:3557` | fits | attempts=44 (claimed 44); rejected_obs=43; open_file_ok=True; writes_between=none; target=False; exit=exit_context |
| 15 | `train-00002-of-00012.parquet:3101` | fits | attempts=35 (claimed 35); rejected_obs=34; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 16 | `train-00010-of-00012.parquet:5815` | fits | attempts=6 (claimed 6); rejected_obs=5; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 17 | `train-00006-of-00012.parquet:163` | fits | attempts=56 (claimed 56); rejected_obs=55; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 18 | `train-00005-of-00012.parquet:2001` | fits | attempts=4 (claimed 4); rejected_obs=4; open_file_ok=True; writes_between=none (message 20 `create` follows the episode); target=False; exit=submitted (exit_context) |
| 19 | `train-00002-of-00012.parquet:571` | fits | attempts=26 (claimed 26); rejected_obs=25; open_file_ok=True; writes_between=none; target=False; exit=submitted (exit_context) |
| 20 | `train-00010-of-00012.parquet:6393` | fits | attempts=38 (claimed 38); rejected_obs=37; open_file_ok=True; writes_between=none; target=True; exit=submitted (exit_context) |

Reproduce: `python scripts/audit_ai_assisted.py` from the repo root after `make data` (requires pyarrow).
