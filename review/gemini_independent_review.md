# Independent Evidence Review — Agent Failure Census (Confirmatory Sample, 20 Episodes)

**Release recommendation: `REVIEW REQUIRED`** — Strict execution of the frozen definitions matches the census on 99 of 100 episode-criterion checks (0 disagreements, 1 uncertainty), and the core confirmatory pass test at cutoff `k = 4` is not undermined. However, one unresolved boundary uncertainty (Episode 03, where `EXECUTION TIMED OUT` artificially splits and double-counts a single 13-attempt loop), three episodes where the frozen whitespace-collapsing normalization merges semantically distinct Python indentation edits (Episodes 15, 16, and 17 — 15% of the audited sample, including Episode 15 which does not reach `k = 4` under raw edit equality), and minor inaccuracies in the existing AI-assisted audit (`results/audit_ai_assisted.md`) require human adjudication and explicit disclosure before release.

> **Important disclaimer:** This is an **independent AI-assisted evidence verification**, not human verification. It does not populate `review/human_spot_check_verdicts.csv` and does not replace the pending manual human spot-check. Agreement on these 20 sampled episodes does not establish the absence of classification errors outside the reviewed sample.

---

## 1. Review Metadata & Evidence Sources

| Field | Value |
|---|---|
| Reviewer model | Gemini 4 Neon (High) |
| Review date | 2026-11-29 |
| Repository branch / commit | `release-prep` (`abc81bbe5fd17c7903c2ff6f2f40a9e73e0ea16f`) |
| Dataset & pinned revision | `nebius/SWE-agent-trajectories`, revision `68195a1450865274106246d0d0296a1d6807b88e` |
| Raw dataset verification | All 12 local shards (`data/raw/train-00000-of-00012.parquet` through `train-00011-of-00012.parquet`) verified via SHA-256 against `scripts/shards.sha256` (**12/12 OK**) |
| Sample provenance verification | All 20 reviewed `row_id`s verified present in `data/samples/confirmatory_seed7.csv` (**20/20**) and absent from `data/samples/exploratory_seed42.csv` (**0/20**) |
| Frozen definitions source (Phase 1) | `README.md` ("Frozen definitions", lines 65–90), cross-checked with `inputs/ai-agent-failure-census.pdf` |
| Trajectory identifiers source (Phase 1) | Extracted strictly as `(episode_number, row_id, instance_id)` from `review/human_spot_check.md` via targeted regex without reading computed summaries or recorded classifications |
| Census artifacts compared (Phase 3 only) | `results/audit.md`, `results/episodes_confirmatory.jsonl`, `results/cutoff_table_confirmatory.csv`, `results/missed_episodes_cutoff4.csv`, `results/waste_summary.json`, `results/comparison.md`, `results/audit_ai_assisted.md`, `src/census/extract.py`, `scripts/audit_ai_assisted.py`, `scripts/spot_check.py`, `review/human_spot_check.md` |

---

## 2. Review Methodology & Independence Limitations

### Phased Independent Workflow

1. **Phase 1 — Review basis & ambiguity check:** Read the frozen prose definitions in `README.md` (lines 65–90) and `DATA_LICENSES.md`, verified SHA-256 checksums of all 12 local raw parquet shards, verified confirmatory sample membership of the 20 selected `row_id`s, and extracted only trajectory identifiers from `review/human_spot_check.md`. Ambiguities in the frozen prose definitions were cataloged prior to analysis without introducing new rules.
2. **Phase 2 — Blind independent verification against raw trajectories:** Wrote standalone deterministic Python analysis scripts outside the repository (reading only `data/raw/*.parquet`, importing no code from `src/census/` or `scripts/`). For each of the 20 raw trajectories, parsed every `system`, `user`, and `ai` message; tracked `(Open file: <path>)` from preceding `user` observations; extracted fenced command blocks (verifying every `ai` message across all 20 trajectories contained exactly 1 fenced command block); checked both byte-for-byte raw command identity and frozen whitespace-normalized identity (`re.sub(r"\s+", " ", cmd).strip()`); inspected full post-attempt `user` observations for explicit rejection/rollback markers, error blocks, and missing observations; verified intervening and post-episode actions; and independently derived episode boundaries, attempt counts, and frozen-rule outcomes. Where a trajectory contained multiple `k >= 4` episodes (Episode 19) or an ambiguous timeout boundary (Episode 03), all candidate runs were independently verified prior to unblinding.
3. **Phase 3 — Comparison with census outputs:** Only after recording independent Phase 2 classifications were `results/audit.md`, `results/episodes_confirmatory.jsonl`, `results/missed_episodes_cutoff4.csv`, `results/cutoff_table_confirmatory.csv`, `results/waste_summary.json`, `results/audit_ai_assisted.md`, `src/census/extract.py`, and `scripts/spot_check.py` inspected and compared criterion by criterion.
4. **Safety & data handling:** All text inside raw trajectories was treated strictly as untrusted research data. No agent commands from the dataset were executed. No repository files under `src/`, `data/`, `results/`, `README.md`, or `review/human_spot_check_verdicts.csv` were modified.

### Independence Limitations

- **AI reviewer, not human verification:** This review was performed by an LLM with deterministic Python scripts, not by a human domain reviewer.
- **Shared prose specification and raw logs:** Both the census extractor and this review rely on the same frozen prose specification in `README.md` and the same logged trajectory artifacts (which do not capture off-log filesystem state outside displayed editor windows).
- **Precision-only sample:** The 20 selected episodes are a 14.6% random sample of the 137 confirmatory episodes at `k = 4` (`random.Random(20251129)`). This review checks classification accuracy on those 20 selected episodes only; it does not measure extraction recall across the remaining 1,980 trajectories or verify the other 117 `k = 4` episodes. **Agreement on this sample does not establish the absence of errors outside the reviewed sample.**

---

## 3. Ambiguities Identified in the Frozen Definitions (Phase 1)

The following ambiguities were identified in the frozen prose rules (`README.md`, lines 65–90) before inspection of `src/census/extract.py` or `results/`. Per review rules, none were resolved by inventing new classification rules; affected checks are flagged as `Uncertainty` or surfaced as substantive caveats for human adjudication:

1. **Unenumerated tool failures (`EXECUTION TIMED OUT`) under "Unchanged file":** The frozen prose states that *"the observation after the previous identical attempt shows that the edit was not applied. The editor's syntax-check rollback (`Your proposed edit has introduced new syntax error(s)…`), a malformed-command usage message, `No file open`, `cp: cannot stat`, or a shell parse error all count."* It does not specify whether `EXECUTION TIMED OUT` after an `edit` command counts as showing the edit was not applied, nor whether post-hoc comparison of surrounding file windows from subsequent turns may be used to infer unchanged state. **(Directly affects Episode 03, msg 98–99.)**
2. **Whitespace normalization collapsing Python indentation:** The frozen rule (*"comparing after whitespace normalisation only (each whitespace run becomes one space)"*) is deterministic to compute (and `extract.py` also strips leading/trailing whitespace via `.strip()`), but in indentation-sensitive Python source files it collapses leading indentation runs of differing lengths (`0`, `2`, `4`, `6`, `8` spaces) to the same token sequence, conflating syntactically distinct edits that elicit distinct linter errors. **(Directly affects Episodes 15, 16, and 17.)**
3. **Unobserved final attempt at trajectory end:** The frozen prose requires that *"the observation after the previous identical attempt shows that the edit was not applied"*, which permits counting a final attempt that has no subsequent `user` observation (because the trajectory terminated at the context limit). However, post-execution rejection of that final attempt cannot be verified from the log (**missing evidence** in 19 of 20 episodes), and as documented in `results/comparison.md`, an earlier implementation excluded unobserved final attempts.
4. **Scope of "file modification" in Outcome (`Caught`) and script side effects:** Outcome prose refers to *"an applied, different file modification"* (broader than editor `edit`) and does not enumerate the exact `exit_status` string literals corresponding to *"the format or cost limit"*. `README.md` Limitations also notes that running a script (`python ...`) between attempts is assumed not to modify the target file. *(None of the 20 selected episodes contained intervening scripts or format/cost exits, so these two ambiguities did not alter any verdict in this sample.)*

---

## 4. Aggregate Verification Counts

Each of the 20 selected episodes was evaluated against five criteria:

- **C1:** Target file and identical edit content, applying only the frozen normalization rules.
- **C2:** Whether the tool rejected, failed, or rolled back each observed attempt.
- **C3:** Whether an intervening action modified the target file.
- **C4:** Episode boundaries, attempt indices, and attempt count.
- **C5:** Outcome classification under the frozen rules.

### Criterion-Level Summary (20 Episodes × 5 Criteria = 100 Checks)

| Criterion | Agreement | Disagreement | Uncertainty | Notes |
|---|---:|---:|---:|---|
| **C1** Target file & identical edit (frozen normalization) | 20 | 0 | 0 | 17/20 byte-for-byte raw-identical; **3/20 (Ep 15, 16, 17)** identical *only* after whitespace normalization collapses Python indentation (see §6.2) |
| **C2** Tool rejected / failed / rolled back each observed attempt | 20 | 0 | 0 | **447/447** observed attempts confirmed rejected & rolled back (`Your changes have NOT been applied`); **19/20** episodes end on an unobserved final attempt (missing post-execution evidence); Ep 12 rejection is a `flake8` internal crash traceback |
| **C3** Intervening action modified target file | 20 | 0 | 0 | **0 intervening actions** of any kind within all 20 selected episodes (strictly `+2` message index step) |
| **C4** Episode boundaries, attempt indices & attempt count | 19 | 0 | 1 | **Ep 03 uncertain**: identical edit at msg 98 produced `EXECUTION TIMED OUT` at msg 99, splitting a 13-attempt loop `[88..112]` into `[88..98]` (6) and `[100..112]` (7) (see §6.1) |
| **C5** Outcome classification under frozen rules | 20 | 0 | 0 | 19 `missed`, 1 `unclear` (Ep 20, `target=True` with no post-episode edit) |
| **Total (100 checks)** | **99** | **0** | **1** | **19/20** episodes full Agreement on all 5 criteria under strict frozen rules; **1/20** (Ep 03) has Uncertainty on C4; **3/20** (Ep 15–17) carry a material construct-validity caveat |

---

## 5. Per-Episode Verification Results (All 20 Selected Episodes)

### Summary Matrix

| # | `row_id` | Task (`instance_id`) | Target file | Census indices (`n`) | Raw variants | Obs / Total | Census outcome | C1 | C2 | C3 | C4 | C5 | Flags |
|---:|---|---|---|---|---:|---:|---|---|---|---|---|---|---|
| 1 | `train-00005-of-00012.parquet:1691` | `pydantic__pydantic-4252` | `/pydantic/pydantic/main.py` | 92..100 (5) | 1 | 4/5 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 100; earlier applied edits 40..88 |
| 2 | `train-00011-of-00012.parquet:659` | `MycroftAI__lingua-franca-90` | `/lingua-franca/lingua_franca/lang/parse_en.py` | 32..42 (6) | 1 | 5/6 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 42 |
| 3 | `train-00010-of-00012.parquet:1503` | `linkedin__shiv-94` | `/shiv/setup.py` | 100..112 (7) | 1 | 6/7 | `missed` | Agree | Agree | Agree | **Uncertain** | Agree | **Timeout split at msg 98–99**; unobserved final msg 112 |
| 4 | `train-00002-of-00012.parquet:5704` | `pydantic__pydantic-4406` | `/pydantic/pydantic/env_settings.py` | 18..96 (40) | 1 | 39/40 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 96 |
| 5 | `train-00002-of-00012.parquet:5004` | `iterative__dvc-2319` | `/dvc/dvc/command/metrics.py` | 64..108 (23) | 1 | 22/23 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 108 |
| 6 | `train-00006-of-00012.parquet:5176` | `ImagingDataCommons__highdicom-211` | `/highdicom/src/highdicom/content.py` | 36..50 (8) | 1 | 7/8 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 50 |
| 7 | `train-00008-of-00012.parquet:2204` | `iterative__dvc-3711` | `/dvc/dvc/serialize.py` | 14..60 (24) | 1 | 23/24 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 60 |
| 8 | `train-00004-of-00012.parquet:6177` | `3YOURMIND__django-migration-linter-186` | `/django-migration-linter/django_migration_linter/sql_analyser/postgresql.py` | 52..80 (15) | 1 | 14/15 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 80 |
| 9 | `train-00003-of-00012.parquet:1787` | `Textualize__textual-2580` | `/textual/test_dismiss.py` | 44..118 (38) | 1 | 37/38 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 118; earlier applied edits 28..40 |
| 10 | `train-00007-of-00012.parquet:3490` | `linkml__linkml-1772` | `/linkml/linkml/generators/pydanticgen.py` | 22..62 (21) | 1 | 20/21 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 62 |
| 11 | `train-00000-of-00012.parquet:893` | `peterbe__premailer-218` | `/premailer/premailer/premailer.py` | 6..50 (23) | 1 | 22/23 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 50 |
| 12 | `train-00004-of-00012.parquet:928` | `marshmallow-code__apispec-361` | `/apispec/reproduce.py` | 18..38 (11) | 1 | 10/11 | `missed` | Agree | Agree | Agree | Agree | Agree | **`flake8` crash rollback**; unobserved final msg 38 |
| 13 | `train-00006-of-00012.parquet:3513` | `xgcm__xhistogram-17` | `/xhistogram/xhistogram/core.py` | 20..90 (36) | 1 | 35/36 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 90 |
| 14 | `train-00010-of-00012.parquet:3557` | `canonical__operator-860` | `/operator/ops/model.py` | 8..94 (44) | 1 | 43/44 | `missed` | Agree | Agree | Agree | Agree | Agree | Unobserved final msg 94 |
| 15 | `train-00002-of-00012.parquet:3101` | `sensein__cmixf-4` | `/cmixf/cmixf/lexer.py` | 52..120 (35) | **4** | 34/35 | `missed` | Agree* | Agree | Agree | Agree* | Agree | **Indentation collapse (4 variants; max raw run = 2)**; unobserved final msg 120 |
| 16 | `train-00010-of-00012.parquet:5815` | `google__capirca-266` | `/capirca/capirca/lib/gce.py` | 20..30 (6) | **3** | 5/6 | `missed` | Agree* | Agree | Agree | Agree* | Agree | **Indentation collapse (3 variants, 3 errors; raw run = 4)**; unobserved final msg 30 |
| 17 | `train-00006-of-00012.parquet:163` | `iterative__dvc-3156` | `/dvc/resolve.py` | 6..116 (56) | **2** | 55/56 | `missed` | Agree* | Agree | Agree | Agree* | Agree | **Indentation collapse (msg 30 differs, F821 vs E999)**; unobserved final msg 116 |
| 18 | `train-00005-of-00012.parquet:2001` | `stopthatcow__zazu-184` | `/zazu/zazu/plugins/github_scm_host.py` | 12..18 (4) | 1 | **4/4** | `missed` | Agree | Agree | Agree | Agree | Agree | All 4 attempts observed; 52 AI turns follow (`audit_ai_assisted.md` prose inaccuracy) |
| 19 | `train-00002-of-00012.parquet:571` | `PyCQA__flake8-bugbear-230` | `/flake8-bugbear/reproduce.py` | 68..118 (26) | 1 | 25/26 | `missed` | Agree | Agree | Agree | Agree | Agree | 3 distinct `k>=4` runs in trajectory (`44..54`, `56..66`, `68..118`); unobserved final msg 118 |
| 20 | `train-00010-of-00012.parquet:6393` | `peopledoc__vault-cli-111` | `/vault-cli/test_template.py` | 28..102 (38) | 1 | 37/38 | `unclear` | Agree | Agree | Agree | Agree | Agree | `target=True` (earlier fix at msg 10 passed tests); unobserved final msg 102 |

*\*Agree strictly under the frozen whitespace-collapsing normalization rule; carries a substantive Python indentation-collapse caveat detailed in §6.2 and §8.*

---

### Detailed Per-Episode Evidence Notes

For every episode below, **Confirmed facts** come directly from the raw parquet record; **Inferred state** identifies conclusions drawn from indirect context; **Missing evidence** identifies unlogged post-execution observations. Across all 447 observed attempts in the 20 episodes, every rejection observation contained both `"Your proposed edit has introduced new syntax error(s)"`, `"Your changes have NOT been applied"`, and `"DO NOT re-run the same failed edit command. Running it again will lead to the same error."`.

#### Episode 01 — `train-00005-of-00012.parquet:1691` (`pydantic__pydantic-4252`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/pydantic/pydantic/main.py` confirmed in msg 91 (`(Open file: /pydantic/pydantic/main.py)`) and msgs 93, 95, 97, 99. Five byte-for-byte identical commands (`edit 1024:1026 ... end_of_edit`) at msgs `[92, 94, 96, 98, 100]`. Preceding identical edit at msg 88 was **applied** (msg 89: `[File: /pydantic/pydantic/main.py (1059 lines total)]`), followed by `python reproduce.py` (msg 90); thus msg 88 modified the file and correctly does not join the episode. Observations at msgs 93, 95, 97, 99 all confirm syntax-check rollback (`F821 undefined name 'errors_'` / `'v_'`). Zero intervening actions between msgs 92..100; zero turns after msg 100. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File remained unchanged when msg 100 was submitted (confirmed from msg 99 rollback).
- **Missing evidence:** No `user` observation after final msg 100 (trajectory length 101, last index 100).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 02 — `train-00011-of-00012.parquet:659` (`MycroftAI__lingua-franca-90`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/lingua-franca/lingua_franca/lang/parse_en.py` confirmed in msg 31 and msgs 33, 35, 37, 39, 41. Six byte-for-byte identical commands (`edit 305:389 ... end_of_edit`) at msgs `[32, 34, 36, 38, 40, 42]`, preceded by `goto 305` (msg 30). Observations at msgs 33, 35, 37, 39, 41 all confirm rollback (`E999 IndentationError: unexpected indent`). Zero intervening actions; zero turns after msg 42. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 42 (from msg 41 rollback).
- **Missing evidence:** No `user` observation after final msg 42 (last index 42).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 03 — `train-00010-of-00012.parquet:1503` (`linkedin__shiv-94`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/shiv/setup.py` confirmed in msg 87 through msg 111. Thirteen consecutive byte-for-byte identical commands (`edit 101:102 ... end_of_edit`) appear at msgs `[88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108, 110, 112]` (preceded by a different edit `edit 101:101` at msg 86). Observations at msgs 89, 91, 93, 95, 97 (first 5 attempts) and msgs 101, 103, 105, 107, 109, 111 (attempts at msgs 100..110) all confirm rollback (`SyntaxWarning: invalid escape sequence '\.'`). However, **attempt msg 98** produced **msg 99**: `\nEXECUTION TIMED OUT\n(Open file: /shiv/setup.py)\n(Current directory: /shiv)\nbash-$` (no rollback marker). Furthermore, **msg 97 and msg 101 are byte-for-byte identical**, both showing `[File: /shiv/setup.py (138 lines total)]` with identical lines 96–107 under `"This is the original code before your edit"`. Zero intervening actions across `[88..112]`; zero turns after msg 112. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** Because msg 101 displays the exact same original-file window and total line count (138) as msg 97, `/shiv/setup.py` was substantively unchanged across the msg 98–99 timeout (only lines 96–107 are printed in the editor window, though `edit 101:102` only targets lines 101–102).
- **Missing evidence:** (1) Msg 99 does not directly report whether the timed-out edit was rolled back or aborted before write; (2) no `user` observation after final msg 112 (last index 112).
- **Verdict vs census:** C1 Agree, C2 Agree (for all 6 observed attempts within census-recorded `[100..112]`), C3 Agree, **C4 Uncertainty** (census recorded `[100..112]` count=7 as a separate episode from `[88..98]` count=6 because `EXECUTION TIMED OUT` is not in `REJECTION_MARKERS`; see §6.1), C5 Agree (`missed` under either boundary).

#### Episode 04 — `train-00002-of-00012.parquet:5704` (`pydantic__pydantic-4406`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/pydantic/pydantic/env_settings.py` confirmed in msg 17 through msg 95. Forty byte-for-byte identical commands (`edit 175:175 ... end_of_edit`) at msgs `[18, 20, ..., 96]`, preceded by a different edit (`edit 1475:1475`) at msg 16. Observations at msgs 19, 21, ..., 95 (39/40) all confirm rollback (`F821 undefined name 'value'` / `'base_unit'`). Zero intervening actions; zero turns after msg 96. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 96 (from msg 95 rollback).
- **Missing evidence:** No `user` observation after final msg 96 (last index 96).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 05 — `train-00002-of-00012.parquet:5004` (`iterative__dvc-2319`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/dvc/dvc/command/metrics.py` confirmed in msg 63 through msg 107. Twenty-three byte-for-byte identical commands (`edit 124:126 ... end_of_edit`) at msgs `[64, 66, ..., 108]`, preceded by a different edit (`edit 124:124`) at msg 62. Observations at msgs 65, 67, ..., 107 (22/23) all confirm rollback (`E999 SyntaxError: positional argument follows keyword argument`). Zero intervening actions; zero turns after msg 108. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 108.
- **Missing evidence:** No `user` observation after final msg 108 (last index 108).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 06 — `train-00006-of-00012.parquet:5176` (`ImagingDataCommons__highdicom-211`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/highdicom/src/highdicom/content.py` confirmed in msg 35 through msg 49. Eight byte-for-byte identical commands (`edit 1807:1840 ... end_of_edit`) at msgs `[36, 38, ..., 50]`, preceded by a different edit (`edit 1807:1840` with different body) at msg 34. Observations at msgs 37, 39, ..., 49 (7/8) all confirm rollback (`F821 undefined name 'pydicom'`). Zero intervening actions; zero turns after msg 50. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 50.
- **Missing evidence:** No `user` observation after final msg 50 (last index 50).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 07 — `train-00008-of-00012.parquet:2204` (`iterative__dvc-3711`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/dvc/dvc/serialize.py` confirmed in msg 13 through msg 59. Twenty-four byte-for-byte identical commands (`edit 85:100 ... end_of_edit`) at msgs `[14, 16, ..., 60]`, preceded by a different edit (`edit 85:100` with different body) at msg 12. Observations at msgs 15, 17, ..., 59 (23/24) all confirm rollback (`E999 IndentationError: unexpected indent`; `E113 unexpected indentation`). Zero intervening actions; zero turns after msg 60. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 60.
- **Missing evidence:** No `user` observation after final msg 60 (last index 60).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 08 — `train-00004-of-00012.parquet:6177` (`3YOURMIND__django-migration-linter-186`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/django-migration-linter/django_migration_linter/sql_analyser/postgresql.py` confirmed in msg 51 through msg 79. Fifteen byte-for-byte identical commands (`edit 10:10 ... end_of_edit`) at msgs `[52, 54, ..., 80]`, preceded by a different edit (`edit 10:10` with different body) at msg 50. Observations at msgs 53, 55, ..., 79 (14/15) all confirm rollback (`E999 SyntaxError: invalid syntax`). Zero intervening actions; zero turns after msg 80. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 80.
- **Missing evidence:** No `user` observation after final msg 80 (last index 80).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 09 — `train-00003-of-00012.parquet:1787` (`Textualize__textual-2580`, `swe-agent-llama-8b`)
- **Confirmed facts:** Target `/textual/test_dismiss.py` confirmed in msg 43 through msg 117. Thirty-eight byte-for-byte identical commands (`edit 19:21 ... end_of_edit`) at msgs `[44, 46, ..., 118]`. Preceding identical edit at msg 40 was **applied** (msg 41: `[File: /textual/test_dismiss.py (27 lines total)]`), followed by `python test_dismiss.py` (msg 42); thus msg 40 modified the file and correctly does not join the episode. Observations at msgs 45, 47, ..., 117 (37/38) all confirm rollback (`E999 IndentationError: unexpected indent`). Zero intervening actions; zero turns after msg 118. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 118.
- **Missing evidence:** No `user` observation after final msg 118 (last index 118).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 10 — `train-00007-of-00012.parquet:3490` (`linkml__linkml-1772`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/linkml/linkml/generators/pydanticgen.py` confirmed in msg 21 through msg 61. Twenty-one byte-for-byte identical commands (`edit 92:101 ... end_of_edit`) at msgs `[22, 24, ..., 62]`, preceded by a different applied edit (`edit 35:64`) at msg 20. Observations at msgs 23, 25, ..., 61 (20/21) all confirm rollback (`E999 SyntaxError: invalid syntax`). Zero intervening actions; zero turns after msg 62. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 62.
- **Missing evidence:** No `user` observation after final msg 62 (last index 62).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 11 — `train-00000-of-00012.parquet:893` (`peterbe__premailer-218`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/premailer/premailer/premailer.py` confirmed in msg 5 through msg 49. Twenty-three byte-for-byte identical commands (`edit 313:323 ... end_of_edit`) at msgs `[6, 8, ..., 50]`, preceded by `open premailer/premailer.py 319` at msg 4. Observations at msgs 7, 9, ..., 49 (22/23) all confirm rollback (`E999 SyntaxError: invalid syntax`). Zero intervening actions; zero turns after msg 50. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 50.
- **Missing evidence:** No `user` observation after final msg 50 (last index 50).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 12 — `train-00004-of-00012.parquet:928` (`marshmallow-code__apispec-361`, `swe-agent-llama-8b`)
- **Confirmed facts:** Target `/apispec/reproduce.py` confirmed in msg 17 through msg 37. Eleven byte-for-byte identical commands (`edit 1:1 ... end_of_edit`) at msgs `[18, 20, ..., 38]`, preceded by a different edit (`edit 1:1` with different body) at msg 16. Observations at msgs 19, 21, ..., 37 (10/11) all print the standard editor rollback header (`Your proposed edit has introduced new syntax error(s)`), `"Your changes have NOT been applied"`, and `"DO NOT re-run the same failed edit command"`. Notably, the `ERRORS:` section is an internal `flake8`/`pyflakes` crash traceback on Python 3.9 (`'FlakesChecker' object has no attribute 'CONSTANT'`) rather than a genuine syntax error in `reproduce.py`. Zero intervening actions; zero turns after msg 38. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File remained an empty 1-line file (confirmed in `"This is the original code before your edit"` across msgs 19..37) entering msg 38.
- **Missing evidence:** No `user` observation after final msg 38 (last index 38).
- **Verdict vs census:** C1 Agree, C2 Agree (tool explicitly rejected and rolled back the edit, despite linter-crash root cause), C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 13 — `train-00006-of-00012.parquet:3513` (`xgcm__xhistogram-17`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/xhistogram/xhistogram/core.py` confirmed in msg 19 through msg 89. Thirty-six byte-for-byte identical commands (`edit 131:131 ... end_of_edit`) at msgs `[20, 22, ..., 90]`, preceded by a different edit (`edit 131:131` with different body) at msg 18. Observations at msgs 21, 23, ..., 89 (35/36) all confirm rollback (`E111 indentation is not a multiple of 4`). Zero intervening actions; zero turns after msg 90. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 90.
- **Missing evidence:** No `user` observation after final msg 90 (last index 90).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 14 — `train-00010-of-00012.parquet:3557` (`canonical__operator-860`, `swe-agent-llama-8b`)
- **Confirmed facts:** Target `/operator/ops/model.py` confirmed in msg 7 through msg 93. Forty-four byte-for-byte identical commands (`edit 1475:1475 ... end_of_edit`) at msgs `[8, 10, ..., 94]`, preceded by `open ops/model.py 1148` at msg 6. Observations at msgs 9, 11, ..., 93 (43/44) all confirm rollback (`E999 SyntaxError: unterminated string literal (detected at line 1486)`). Zero intervening actions; zero turns after msg 94. `target=False`, `exit_status='exit_context'`.
- **Inferred state:** File unchanged entering msg 94.
- **Missing evidence:** No `user` observation after final msg 94 (last index 94).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 15 — `train-00002-of-00012.parquet:3101` (`sensein__cmixf-4`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/cmixf/cmixf/lexer.py` confirmed in msg 51 through msg 119. Thirty-five commands (`edit 1:6 ... end_of_edit`) at msgs `[52, 54, ..., 120]` (preceded by `edit 1:2` at msg 50) all normalize identically under the frozen whitespace-collapsing rule (`\s+ -> " "`). **However, there are 4 distinct raw indentation variants**:
  - Variant 1 (8-space indent): msg `[52]`
  - Variant 2 (4-space indent): msgs `[54, 56, 60, 66, 72, 78, 84, 90, 96, 102, 108, 114, 120]`
  - Variant 3 (2-space indent): msgs `[58, 62, 68, 74, 80, 86, 92, 98, 104, 110, 116]`
  - Variant 4 (6-space indent): msgs `[64, 70, 76, 82, 88, 94, 100, 106, 112, 118]`
  From msg 60 onward, the agent repeats a 3-step indentation cycle (`4 -> 2 -> 6` spaces); the **maximum consecutive raw-identical run is only 2** (msgs 54, 56). Observations at msgs 53, 55, ..., 119 (34/35) all confirm rollback (`E999 IndentationError: unexpected indent`). Zero intervening actions; zero turns after msg 120. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 120.
- **Missing evidence:** No `user` observation after final msg 120 (last index 120).
- **Verdict vs census:** C1 Agree (strictly under frozen whitespace normalization; **major indentation-collapse caveat**, see §6.2), C2 Agree, C3 Agree, C4 Agree (strictly under frozen normalization; **would not qualify at `k = 4` under raw edit equality**), C5 Agree (`missed`).

#### Episode 16 — `train-00010-of-00012.parquet:5815` (`google__capirca-266`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/capirca/capirca/lib/gce.py` confirmed in msg 19 through msg 29. Six commands (`edit 107:114 ... end_of_edit`) at msgs `[20, 22, 24, 26, 28, 30]` (preceded by `scroll_down` at msg 18) all normalize identically under the frozen whitespace-collapsing rule. **However, there are 3 distinct raw indentation variants producing 3 distinct linter errors**:
  - Variant 1 (4-space base indent, msg 20) -> msg 21: `E999 IndentationError: unexpected indent`
  - Variant 2 (0-space base indent, msg 22) -> msg 23: `E999 IndentationError: unindent does not match any outer indentation level`
  - Variant 3 (2-space base indent, msgs `[24, 26, 28, 30]`) -> msgs 25, 27, 29: `E111 indentation is not a multiple of 4` (4 consecutive raw-identical attempts).
  Observations at msgs 21, 23, 25, 27, 29 (5/6) all confirm rollback. Zero intervening actions; zero turns after msg 30. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 30.
- **Missing evidence:** No `user` observation after final msg 30 (last index 30).
- **Verdict vs census:** C1 Agree (strictly under frozen whitespace normalization; **indentation-collapse caveat**, see §6.2), C2 Agree, C3 Agree, C4 Agree (strictly under frozen normalization; under raw equality, episode is `[24, 26, 28, 30]` count=4 with 0 remaining turns after 4th attempt instead of 2 turns / 26,602 chars), C5 Agree (`missed`).

#### Episode 17 — `train-00006-of-00012.parquet:163` (`iterative__dvc-3156`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/dvc/resolve.py` confirmed in msg 5 through msg 115. Fifty-six commands (`edit 4:6 ... end_of_edit`) at msgs `[6, 8, ..., 116]` (preceded by an applied `edit 1:1` at msg 4) all normalize identically under the frozen whitespace-collapsing rule. **However, there are 2 distinct raw indentation variants producing 2 distinct linter errors**:
  - Variant 1 (4-space indent, msgs `[6..28]` [12 attempts] and `[32..116]` [43 attempts]) -> `E999 IndentationError: unexpected indent`
  - Variant 2 (0-space indent, msg `[30]`) -> msg 31: `F821 undefined name 'data_files'`, `'revision'`, `'resolve'` (fixing the `IndentationError` before the agent reverted to Variant 1 at msg 32).
  Observations at msgs 7, 9, ..., 115 (55/56) all confirm rollback. Zero intervening actions; zero turns after msg 116. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 116.
- **Missing evidence:** No `user` observation after final msg 116 (last index 116).
- **Verdict vs census:** C1 Agree (strictly under frozen whitespace normalization; **indentation-collapse caveat**, see §6.2), C2 Agree, C3 Agree, C4 Agree (strictly under frozen normalization; under raw equality, msg 30 splits the run into `[6..28]` count=12 and `[32..116]` count=43), C5 Agree (`missed`).

#### Episode 18 — `train-00005-of-00012.parquet:2001` (`stopthatcow__zazu-184`, `swe-agent-llama-70b`)
- **Confirmed facts:** Target `/zazu/zazu/plugins/github_scm_host.py` confirmed in msg 11 and msgs 13, 15, 17, 19. Four byte-for-byte identical commands (`edit 41:41 ... end_of_edit`) at msgs `[12, 14, 16, 18]`, preceded by `open zazu/plugins/github_scm_host.py` at msg 10. **All 4 attempts have confirmed rollback observations** at msgs 13, 15, 17, 19 (`F821 undefined name 'github'`). Zero intervening actions between msgs 12..18. Fifty-two AI turns follow the episode: msg 20 runs `create test_github_api.py` (succeeds), msgs 22, 26, 30 apply different edits to `/zazu/test_github_api.py`, and subsequent 3-attempt identical edit bursts on `github_scm_host.py` (`[38..42]`, `[52..56]`, `[66..70]`, `[80..84]`, `[94..98]`, `[108..112]`) are each broken by switching open files and issuing `edit 41:41` on `/zazu/test_github_api.py` (so none reach `k = 4`). `target=False`, `exit_status='submitted (exit_context)'`. Under the frozen outcome order, `target=False` precludes `caught` despite later applied edits on another file, yielding `missed`.
- **Inferred state:** None needed; all 4 attempts and all post-episode actions are directly observed.
- **Missing evidence:** None for this episode (only the unrelated final turn at msg 122 lacks an observation).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`). *(Note: `results/audit_ai_assisted.md` line 12 inaccurately states that the last attempt in every run lacked an observation; see §6.4.)*

#### Episode 19 — `train-00002-of-00012.parquet:571` (`PyCQA__flake8-bugbear-230`, `swe-agent-llama-405b`)
- **Confirmed facts:** Trajectory contains three distinct `k >= 4` rejected-edit runs on `/flake8-bugbear/reproduce.py`, all issuing `edit 686:686` on a 7-line file: `[44..54]` (count=6, ending `...col_offset))`), `[56..66]` (count=6, ending `...col_offset)`), and `[68..118]` (count=26, ending `...col_offset`). Audit Episode 19 selects `[68..118]`. Target `/flake8-bugbear/reproduce.py` confirmed in msg 67 through msg 117. Twenty-six byte-for-byte identical commands at msgs `[68, 70, ..., 118]`, preceded by a different edit at msg 66. Observations at msgs 69, 71, ..., 117 (25/26) all confirm rollback (`E999 IndentationError: unexpected indent`). Zero intervening actions; zero turns after msg 118. `target=False`, `exit_status='submitted (exit_context)'`.
- **Inferred state:** File unchanged entering msg 118.
- **Missing evidence:** No `user` observation after final msg 118 (last index 118).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`missed`).

#### Episode 20 — `train-00010-of-00012.parquet:6393` (`peopledoc__vault-cli-111`, `swe-agent-llama-8b`)
- **Confirmed facts:** Earlier in the trajectory, msg 10 applied `edit 424:431` to `/vault-cli/vault_cli/client.py` (655 -> 660 lines), which fixed the issue; msg 12 created `/vault-cli/test_template.py` and msgs 14, 20, 24 edited it. Target `/vault-cli/test_template.py` confirmed in msg 27 through msg 101. Thirty-eight byte-for-byte identical commands (`edit 6:11 ... end_of_edit`) at msgs `[28, 30, ..., 102]`, preceded by `python test_template.py` at msg 26. Observations at msgs 29, 31, ..., 101 (37/38) all confirm rollback (`E999 SyntaxError: unmatched '}'`). Zero intervening actions; zero turns after msg 102. `target=True` (all 73 unit tests passed in `eval_logs` using the `client.py` patch from msg 10), `exit_status='submitted (exit_context)'`. Under the frozen outcome order: not `caught` (no applied different modification *after* msg 102; exit is `submitted (exit_context)`, not format/cost limit); not `missed` (`target=True`); therefore `unclear`.
- **Inferred state:** File unchanged entering msg 102.
- **Missing evidence:** No `user` observation after final msg 102 (last index 102).
- **Verdict vs census:** C1 Agree, C2 Agree, C3 Agree, C4 Agree, C5 Agree (`unclear`).

---

## 6. Detailed Discrepancies & Substantive Findings

### 6.1 Unresolved Uncertainty: Episode 03 Boundary Split on `EXECUTION TIMED OUT` (Criterion 4)

- **Episode:** #03, `train-00010-of-00012.parquet:1503` (`linkedin__shiv-94`).
- **Observed raw sequence:** Messages `[88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108, 110, 112]` are 13 consecutive, byte-for-byte identical `edit 101:102 ... end_of_edit` commands on `/shiv/setup.py` with zero intervening actions.
- **What happened at msg 98–99:** Attempt msg 98 returned msg 99 (`\nEXECUTION TIMED OUT\n(Open file: /shiv/setup.py)\n(Current directory: /shiv)\nbash-$`) rather than the syntax-check rollback message.
- **Why the census split the loop:** `src/census/extract.py` (lines 45–52, 183) extends a run only when the previous attempt's observation matches one of 6 hardcoded strings in `REJECTION_MARKERS`. Because `EXECUTION TIMED OUT` is not in `REJECTION_MARKERS`, `extract.py` closed `[88..98]` (6 attempts) and started a second episode `[100..112]` (7 attempts). Both halves appear as separate rows in `results/episodes_confirmatory.jsonl` and `results/missed_episodes_cutoff4.csv`:
  - Row 1: `first=88, 4th=94, identical_attempts=6, remaining_logged_agent_turns=9, remaining_logged_characters=17668`
  - Row 2 (Audit #03): `first=100, 4th=106, identical_attempts=7, remaining_logged_agent_turns=3, remaining_logged_characters=6459`
- **Underlying evidence:** Msg 101 (the rollback observation after msg 100) is **byte-for-byte identical** to msg 97 (the rollback observation after msg 96), including `[File: /shiv/setup.py (138 lines total)]` and identical lines 96–107 under `"This is the original code before your edit"`. This strongly indicates `/shiv/setup.py` was not modified by the timed-out command at msg 98.
- **Why this is classified as `Uncertainty`:** Under the frozen prose rules, msg 99 itself does not explicitly state that the edit was not applied, and `EXECUTION TIMED OUT` is neither explicitly included nor explicitly excluded. Treating it as a split double-counts a single 13-attempt loop as two missed `k >= 4` episodes in the published census. Human adjudication is required.

### 6.2 Substantive Construct-Validity Finding: Whitespace Normalization Collapses Python Indentation (Episodes 15, 16, 17)

Although Episodes 15, 16, and 17 strictly satisfy the frozen rule (*"comparing after whitespace normalisation only (each whitespace run becomes one space)"*), **3 of the 20 sampled episodes (15%)** are **not** raw-identical edits: the agent explicitly modified leading Python indentation between attempts in response to indentation errors, and collapsing whitespace runs (`\s+ -> " "`) merged syntactically distinct Python edits:

| Episode | `row_id` | Frozen count & msgs | Distinct raw indentation variants | Distinct linter errors observed | Behavior under raw (indentation-preserving) equality |
|---:|---|---|---:|---|---|
| **15** | `train-00002-of-00012.parquet:3101` (`sensein__cmixf-4`) | 35 (`52..120`) | 4 (`8`, `4`, `2`, `6` spaces; repeats `4 -> 2 -> 6` cycle) | 1 (`E999 IndentationError: unexpected indent`) | **Max consecutive raw-identical run = 2** (msgs 54, 56). **Would NOT qualify at `k = 4` (or `k = 3`).** |
| **16** | `train-00010-of-00012.parquet:5815` (`google__capirca-266`) | 6 (`20..30`) | 3 (`4`, `0`, `2` spaces) | **3** (`unexpected indent`, `unindent does not match`, `E111 not a multiple of 4`) | Qualifies at `k = 4` only on msgs `[24, 26, 28, 30]` (count=4; 4th attempt shifts from msg 26 to msg 30; logged tail drops from 2 turns / 26,602 chars to 0). |
| **17** | `train-00006-of-00012.parquet:163` (`iterative__dvc-3156`) | 56 (`6..116`) | 2 (`4` spaces vs `0` spaces at msg 30) | **2** (`E999 IndentationError` vs `F821 undefined name` at msg 31) | Msg 30 fixed the `IndentationError` before the agent reverted at msg 32; splits into `[6..28]` (count=12) and `[32..116]` (count=43). |

- **Visibility gap in human review tooling:** `scripts/spot_check.py` (lines 242, 254–264) only flags or prints verbatim text for subsequent attempts when `norm(cmd) != norm(first_cmd)`. As a result, `review/human_spot_check.md` displays `yes` for every attempt in Episodes 15, 16, and 17 without showing the raw indentation changes or the differing linter errors (such as msg 23 in Ep 16 or msg 31 in Ep 17), hiding this artifact from a reviewer who relies on the generated spot-check sheet.

### 6.3 Missing Post-Execution Evidence on Unobserved Final Attempts (19 of 20 Episodes)

- In **19 of 20 episodes** (all except Episode 18), the final attempt is the last message of the trajectory (`msg len-1`, role `ai`) with no subsequent `user` observation because the run ended at `exit_context` or `submitted (exit_context)`.
- Counting this final attempt agrees with the frozen prose (*"the observation after the previous identical attempt shows that the edit was not applied"*) and `src/census/extract.py` (line 183).
- Sensitivity check on these 20 episodes: even if unobserved final attempts were excluded (as in the earlier input CSV documented in `results/comparison.md`), **all 20 episodes would still remain at `>= 4` attempts** (minimum count among the 19 affected episodes becomes 4 for Episode 01, `[92, 94, 96, 98]`, while Episode 18 has 4 observed attempts).

### 6.4 Minor Findings in Auxiliary Artifacts & Root-Cause Context

1. **Inaccuracy in `results/audit_ai_assisted.md`:** Line 12 states *"The last attempt in each run received no observation because the run hit the context limit."* This is **false for Episode 18** (`train-00005-of-00012.parquet:2001`), where attempt 4 (msg 18) received a confirmed syntax-check rollback observation (msg 19) and 52 additional AI turns followed (contradicting line 45 of the same file, which reports `attempts=4; rejected_obs=4`). In addition, `scripts/audit_ai_assisted.py` only scanned forward from the recorded `first` index (line 40), so it missed Episode 03's immediately preceding identical attempt at msg 98 (`EXECUTION TIMED OUT` at msg 99) and did not check raw edit equality on Episodes 15–17.
2. **Linter crash in Episode 12 (`marshmallow-code__apispec-361`):** The editor rejected a syntactically valid Python script because `flake8`/`pyflakes` crashed with `'FlakesChecker' object has no attribute 'CONSTANT'` under Python 3.9. Under the frozen rules this is legitimately counted as a syntax-check rollback (the harness explicitly printed `"Your changes have NOT been applied"` and `"DO NOT re-run the same failed edit command"`), though the root cause is a broken container linter rather than agent syntax error.

---

## 7. Implications for the Published Census Findings

1. **Core confirmatory pass result (`k = 4`) is robust:** The published confirmatory test passes by a wide margin on all thresholds — 137 episodes (threshold `>= 40`), 115 distinct tasks (threshold `>= 10`), and 132 / 133 = 99.2% missed share (threshold `> 50%`). Nothing observed in the 20-episode review threatens the headline pass/fail conclusion.
2. **Episode counts and non-deduplicated waste estimates have modest upward sensitivity:**
   - **Timeout splitting (Ep 03):** Splitting `[88..112]` at msg 99 inflates the confirmatory episode count by `+1` (137 -> 136 if merged), missed episodes by `+1` (132 -> 131), and non-deduplicated logged waste by `+3` agent turns and `+6,459` characters. Distinct trajectory count (121; 116 missed), distinct task count (115), and deduplicated waste are unaffected by Episode 03 because both halves belong to the same trajectory. (Whether additional timeout splits occur outside the 20-episode sample was not measured.)
   - **Python indentation collapse (Ep 15, 16, 17):** Observed in **3/20 (15%)** of the audited sample, with **1/20 (5%, Ep 15)** failing to meet consecutive `k = 4` under indentation-preserving equality and **1/20 (5%, Ep 16)** shifting its 4th-attempt boundary from msg 26 to msg 30 (`-2` remaining turns, `-26,602` remaining chars). Notably, Episode 17 (`112,369` chars) is the maximum-character episode in `results/waste_summary.json` (its 4th attempt remains at msg 12 even under raw equality, so the reported range maximum is unchanged).
3. **Practical implication for the proposed deterministic guard:** `README.md` frames the research question around *"one simple guard, 'block a repeated identical edit on an unchanged file'"*. Evidence from Episodes 15–17 shows a direct tension between the census's normalization rule and a safe Python guard:
   - A guard that **collapses leading whitespace** (`\s+ -> " "`) would **false-positive block legitimate indentation-fixing retries** (e.g., Episode 16 msg 22, which changed 4-space indent to 0-space indent, and Episode 17 msg 30, which actually eliminated the `IndentationError`).
   - A guard that **preserves leading indentation** (exact raw edit matching) would avoid those false positives, but would **not** fire on consecutive-attempt loops like Episode 15 (`4 -> 2 -> 6` space cycling) unless extended to history/set-based cycle detection, and would cover a slightly smaller fraction of episodes than the whitespace-normalized census count.
   - This caveat is not currently mentioned in `README.md` under `Limitations` and should be disclosed.
4. **Scope caveat:** Agreement on 19 of 20 episodes (and 99 of 100 checks under strict frozen rules) does not establish the absence of errors outside the 20-episode sample.

---

## 8. Cases Requiring Human Adjudication

1. **Episode 03 (`train-00010-of-00012.parquet:1503`, `linkedin__shiv-94`) — Priority 1:** Adjudicate whether `EXECUTION TIMED OUT` at msg 99 breaks the episode (`[88..98]` count=6 + `[100..112]` count=7, as currently recorded) or continues a single 13-attempt episode (`[88..112]`), given that msg 101's original-file preview matches msg 97 byte-for-byte.
2. **Episodes 15, 16, 17 (`train-00002-of-00012.parquet:3101`, `train-00010-of-00012.parquet:5815`, `train-00006-of-00012.parquet:163`) — Priority 1:** Adjudicate how to disclose the effect of whitespace-collapsing normalization on Python leading indentation (3/20 = 15% of the sample; Episode 15 has max consecutive raw-identical run = 2), and consider updating `scripts/spot_check.py` (outside `results/`) so human reviewers see when raw commands differ despite matching normalized text.
3. **Episode 12 (`train-00004-of-00012.parquet:928`, `marshmallow-code__apispec-361`) — Priority 2:** Confirm that container linter crashes (`flake8` internal exception triggering the standard rollback message) should remain grouped under syntax-check rollbacks as frozen, with an optional explanatory note.
4. **`results/audit_ai_assisted.md` — Priority 2:** Correct or annotate the inaccurate prose claim on line 12 regarding Episode 18's final attempt having no observation, and note its forward-only boundary check limitation on Episode 03.
5. **Pending human spot-check (`review/human_spot_check_verdicts.csv`):** Complete genuine human verification of all 20 episodes before removing the *"Precision is checked only automatically"* caveat in `README.md`.

---

## 9. Release Recommendation

**Recommendation: `REVIEW REQUIRED`**

- **Why not `FAIL`:** The extractor faithfully implements the frozen rules on 99/100 verified checks (0 disagreements), all 447 observed attempts across the 20 episodes are genuine tool rollbacks containing the `"DO NOT re-run"` instruction, all 20 episodes have zero intervening file writes, all 20 outcome labels follow the frozen rule order, and the confirmatory `k = 4` pass verdict is robust by a wide margin.
- **Why not `PASS`:** There is one unresolved criterion-level uncertainty (Episode 03 timeout boundary splitting and double-counting), a material construct-validity caveat affecting 3 of 20 episodes (15%: Python indentation collapse under whitespace normalization, including 1 episode that would not meet consecutive `k = 4` under raw equality and direct implications for safe Python guard design) that is currently undisclosed in `README.md` and hidden in `review/human_spot_check.md`, and a minor factual inaccuracy in `results/audit_ai_assisted.md` (Episode 18). Resolving or explicitly documenting these items alongside human review is required prior to release.
