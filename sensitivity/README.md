# Post-hoc sensitivity analyses (not confirmatory)

These analyses were chosen **after** the confirmatory results and an independent
review (`review/gemini_independent_review.md`) were seen. They re-run the unmodified
extractor on the existing confirmatory sample (seed 7) under alternative definitions,
to show how much the counts depend on two definitional choices:

- **Whitespace identity:** W0 frozen (collapse all whitespace), W1 keep leading
  indentation, W2 exact text (line endings only).
- **Execution timeouts after an edit:** T0 frozen (ends the detected episode, not necessarily the trajectory), T1 counted as not
  applied, T2 counted as not applied only when the next rejection shows the same
  original-code window and line count.

No new data, models, failure categories, guards or replays. `src/`, `data/` and
`results/` are not written. The frozen baseline (W0 + T0) must reproduce
`results/` exactly or the script stops.

Run from the repository root after `make data` (needs pyarrow):

    python sensitivity/run_sensitivity.py

Outputs (`sensitivity/outputs/`):

| File | Contents |
|---|---|
| `summary.csv` | runs, episodes, tasks, caught/missed/unclear, missed rate with denominator, waste, for all 9 variants |
| `episode_diffs_k4.csv` | every k≥4 episode that is dropped, added or changed relative to the frozen baseline |
| `timeout_instances.csv` | all 33 edit observations that are execution timeouts, with boundary and gate flags |
| `whitespace_difference_kinds.csv` | the 16 frozen episodes whose attempts are not byte-identical, and the kind of difference |
| `audit_sample_reconciliation.json` | attempts, observations and rejection messages in the 20 audit episodes |
| `notes.json` | counts used in the README (timeouts, linter-crash rejections) |

Interpretation and decisions: `review/adjudication.md`.
