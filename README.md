# Failure census of public AI-agent traces: repeated identical edits

Author: Ahmed Mohamed Sayed Belal (independent). Code: MIT. Data: CC-BY-4.0 (see `DATA_LICENSES.md`).

## Finding

In a confirmatory sample of 2,000 public SWE-agent runs, drawn after the definitions
were frozen (Llama 3.1 fine-tunes, one harness; see Method step 2 for one caveat),
121 runs (6.1%) contain an episode in which the agent resubmits the same rejected edit
to an unchanged file at least four times. Of the 133 such episodes with a caught or
missed outcome, 132 are in runs that ended unresolved, 125 of them at the context
limit. After the fourth identical attempt, those runs logged a median of 17.5 more agent
turns (about 14,600 tokens, estimated from characters). That is the size of the logged
tail, not a saving. This measures how often the loop occurred and how those runs ended.
It does not show that blocking the loop would have changed the outcome.

The exact counts depend on two definitional choices. In post-hoc sensitivity analyses
on the same sample (not confirmatory), requiring identical indentation gives 112 runs
(5.6%) and 127 episodes, and also treating execution timeouts as "not applied" gives
125 episodes. In every variant, 99.2% of episodes with a caught or missed outcome are
in unresolved runs (smallest denominator: 121). See
[Sensitivity](#sensitivity-to-two-definitional-choices-post-hoc).

**Running agents in production?** The same method can be applied to your own agent
logs. See [Apply this method to your agents](#apply-this-method-to-your-agents).

## Question

In public SWE-agent trajectories, how often does an agent resubmit the same file edit
after the editor rejected it, leaving the file unchanged? And would one simple guard,
"block a repeated identical edit on an unchanged file", cover enough of those loops,
across enough tasks, where the run otherwise failed, to be worth building and testing?

This repository answers only the first part, and only for traces already logged. It
does not show that the guard would improve task completion or save money. That needs
a replay with the guard switched on.

## Method

1. **Exploratory census (earlier work, seed 42).** An earlier analysis classified failure
   events in a 2,000-trace sample of SWE-agent trajectories and in MAST-Data. It
   picked "identical rolled-back edit loop" as a candidate and chose a cutoff of 4 after
   inspecting the data. That analysis is summarised in `inputs/ai-agent-failure-census.pdf`.
2. **Frozen rule.** The definitions and pass criteria were frozen before the seed-7
   confirmatory sample was drawn. During reimplementation in this repo, three
   ambiguities in them were resolved (outcome order, line range as part of edit
   identity, non-writing actions allowed between attempts). This happened after a first
   confirmatory run by a separate implementation had already produced results. Under
   these choices, 126 of that run's 128 missed episodes match row for row, and the test
   passes on all four criteria. See `results/comparison.md`.
3. **Confirmation on unseen traces (seed 7).** A second 2,000-trace sample, with no
   row and no trace content shared with the first, is run through the same code.

### Data

- `nebius/SWE-agent-trajectories`, revision `68195a1450865274106246d0d0296a1d6807b88e`:
  80,036 trajectories from SWE-agent driven by Llama 3.1 8B / 70B / 405B fine-tunes,
  with `target` (whether the generated patch passed the task's tests) and `exit_status`.
- Row ID = `<parquet file>:<zero-based row>` at that revision. The dataset has no ID
  column.

### Sampling (`src/census/sampling.py`)

- Proportional by `model_name`, without replacement. Per-model sizes by largest
  remainder. One `random.Random(seed)`; models in sorted order; rows of a model sorted
  by (file, row); `rng.sample()`.
- Exploratory: seed 42 over all 80,036 rows → 8B 101, 70B 1,869, 405B 30 rows; 1,343 tasks.
- Confirmatory: seed 7 over the 78,036 rows that remain after removing every
  exploratory row ID and every row whose trajectory is byte-identical to an exploratory
  one (none were). Same allocation; 1,377 tasks.
- Asserted: zero overlap by row ID and by sha256 of the full trajectory. Both row-ID
  lists, with hashes, are in `data/samples/`.

### Frozen definitions (`src/census/extract.py`)

- **Edit**: an agent action that modifies a file. In this harness that is the editor
  command `edit <start>:<end> … end_of_edit` on the currently open file.
  **Identical edit**: same target file and same command text (line range and
  replacement text), comparing after whitespace normalisation only (each whitespace run
  becomes one space).
- **Unchanged file**: the observation after the previous identical attempt shows that
  the edit was not applied. The editor's syntax-check rollback (`Your proposed edit has
  introduced new syntax error(s)…`), a malformed-command usage message, `No file open`,
  `cp: cannot stat`, or a shell parse error all count. In addition, no action in
  between wrote to the file: a `create` of it, a shell write naming it (`>`, `sed -i`,
  `mv`, `cp`, `rm`, `tee`, …), or a git command that rewrites the tree.
- **Episode**: a run of identical edits on an unchanged file within one trajectory,
  i.e. consecutive edit actions, at least 2. Other non-writing actions (open, search,
  running a script) may occur in between. The guard fires at cutoff *k* when an episode
  reaches *k* attempts.
- **Outcome**, checked in this order. *Caught*: after the episode the agent makes an
  applied, different file modification and the task resolves; or an existing harness
  check stops the loop (no edit after the episode and the run ended on the format or
  cost limit). *Missed*: the trajectory ends unresolved, including at the context
  limit. *Unclear*: otherwise.
- **Pass at k = 4 only if all hold**: (a) ≥ 40 episodes; (b) ≥ 10 distinct tasks;
  (c) missed > 50% of caught + missed; (d) one tool shape covers them. (d) holds by
  construction, since every extracted episode is a repeated identical edit on an
  unchanged file; the code re-checks it per episode.

## Results

Exploratory figures in an earlier one-page summary did not reproduce; this repo's
numbers supersede them (see `results/comparison.md`).

Cutoff tables: `results/cutoff_table_{exploratory,confirmatory}.csv`. Per-episode
records: `results/episodes_*.jsonl`.

**Confirmatory sample (seed 7), the test:**

| k | episodes | tasks | caught | missed | unclear | missed / (caught+missed) | (a) | (b) | (c) | (d) | overall |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 530 | 291 | 22 | 500 | 8 | 95.8% | pass | pass | pass | pass | pass |
| 3 | 209 | 151 | 7 | 198 | 4 | 96.6% | pass | pass | pass | pass | pass |
| **4** | **137** | **115** | **1** | **132** | **4** | **99.2%** | pass | pass | pass | pass | **pass** |
| 5 | 113 | 98 | 0 | 109 | 4 | 100% | pass | pass | pass | pass | pass |
| 6 | 102 | 92 | 0 | 98 | 4 | 100% | pass | pass | pass | pass | pass |

**Exploratory sample (seed 42), same code:**

| k | episodes | tasks | caught | missed | unclear | missed / (caught+missed) | overall |
|---|---|---|---|---|---|---|---|
| 2 | 540 | 284 | 26 | 508 | 6 | 95.1% | pass |
| 3 | 212 | 150 | 3 | 205 | 4 | 98.6% | pass |
| 4 | 142 | 117 | 2 | 136 | 4 | 98.6% | pass |
| 5 | 119 | 104 | 1 | 115 | 3 | 99.1% | pass |
| 6 | 106 | 94 | 0 | 103 | 3 | 100% | pass |

Only k = 4 is the frozen test; the other rows are shown for context.

At k = 4, the 137 confirmatory episodes come from 121 trajectories (6.1% of the
sample). 125 of the 132 missed episodes are in runs that ended at the context limit
(`exit_context` or `submitted (exit_context)`); in 6 the run submitted a failing patch
and in 1 it exited early. In 135 of the 137 episodes the editor rejected the edit at
its syntax-check stage; in the other 2 it returned a usage error. In every audited
episode the syntax-check rejection message also told the agent not to re-run the
failed edit (see below).

**Compared with the earlier analysis** (`results/comparison.md`, generated): the
exploratory sampling reproduces exactly (allocation and 1,343 tasks), and all 112
trajectories in the earlier missed-episode CSV fall inside this repository's
confirmatory sample. The counts do not reproduce. Exploratory k = 4 is 142 episodes /
117 tasks / 2-136-4 here versus 121 / 100 / 7-79-35 in the PDF. Confirmatory missed
episodes are 132 here versus 128 in the CSV (126 matched). The comparison file lists
each difference, with an explanation where a computed check supports one; the PDF's
outcome split and k = 3 figures remain unexplained.


**Audit.** An independent AI-assisted check (`results/audit_ai_assisted.md`, script `scripts/audit_ai_assisted.py`, reading the raw trajectories without this repo's extraction code) found 20 of 20 sampled confirmatory episodes fit the definitions. One sentence in it was corrected on 29 Nov 2026 (see the note in the file). A second, independent model-assisted review of the same 20 episodes (`review/gemini_independent_review.md`) agreed on 99 of 100 episode-by-criterion checks, with 1 uncertainty and no disagreements, and raised the timeout and indentation points adjudicated in `review/adjudication.md`. Neither is a human review. A label-blinded human review of the same 20 episodes by the author (`review/audit_human.md`; method and blinding record in `review/blind/README.md`) found 20 of 20 fit the definitions. First and last attempts matched the record in 17 episodes and the outcome label in 19; on re-check against the raw logs, all four differences were reviewer errors or the timeout case described under Limitations.

**The instruction was already there.** The 20 audited episodes contain 466 attempts; 447 received an observation (the other 19 were final attempts cut off when the run ended). All 447 observations are editor rejections at the syntax-check stage (in one episode, audit #12, that stage failed because the linter itself crashed), and in all 447 the harness explicitly told the agent: "DO NOT re-run the same failed edit command. Running it again will lead to the same error." Each audited episode still contains at least four identical attempts. Not every rejection was followed by another identical attempt: in #18 the fourth attempt was rejected and the agent then took a different action. In the other 19 episodes the final attempt received no observation because the run ended. In these episodes the written instruction did not stop the loop; whether an external guard would have changed the outcome is untested.

## Waste estimate (confirmatory, missed episodes at k = 4)

What the logs contain *after* the fourth identical attempt: agent turns, and characters
of all messages (agent and environment). Tokens are an **estimate** (characters ÷ 4),
not tokenizer counts. `results/waste_summary.json`; per-episode rows in
`results/missed_episodes_cutoff4.csv`.

| | median | total | range |
|---|---|---|---|
| Agent turns | 17.5 | 2,708 | 1 – 94 |
| Characters | 58,594 | 7,476,518 | 2,252 – 112,369 |
| Tokens (estimate, chars/4) | ≈ 14,649 | ≈ 1.87 M | ≈ 563 – 28,092 |

132 episodes in 116 trajectories. Some trajectories hold more than one episode, so
their remaining segments overlap. Counting each overlapping segment once gives 2,426
turns and 6,779,849 characters (≈ 1.69 M tokens, estimate).

This is the size of the logged tail, not a saving. With the guard on, the agent would
do something else for those turns, which might cost as much or more.

## Sensitivity to two definitional choices (post-hoc)

Chosen after the confirmatory results and the independent review were seen; same
confirmatory sample, unmodified extractor, frozen baseline reproduced exactly first.
Not a confirmatory test. Details: `sensitivity/`, `review/adjudication.md`.

| Definition | Runs | Episodes (k ≥ 4) | Caught / missed / unclear | Missed / (caught+missed) | Logged turns after 4th attempt (total) |
|---|---|---|---|---|---|
| Frozen (confirmatory) | 121 | 137 | 1 / 132 / 4 | 132/133 = 99.2% | 2,708 |
| Timeouts read as not applied | 121 | 135 | 1 / 130 / 4 | 130/131 = 99.2% | 2,701 |
| Indentation must match (or exact text) | 112 | 127 | 1 / 122 / 4 | 122/123 = 99.2% | 2,473 |
| Both | 112 | 125 | 1 / 120 / 4 | 120/121 = 99.2% | 2,466 |

The frozen pass test holds under every variant.

## Limitations

- **Models**: Llama 3.1 fine-tunes only (8B, 70B, 405B; 70B is 93% of rows). Other
  models may loop more or less.
- **One harness**: SWE-agent with an editor that lints each edit and reverts rejected
  ones. That rollback is what makes "unchanged file" observable here, and it is also
  what makes this loop so common. Harnesses that apply broken edits behave differently.
- **Whitespace normalisation ignores indentation.** Edits that differ only in leading
  indentation count as identical, although in Python that can be a real change. In 16
  of the 137 confirmatory episodes some attempts are not byte-identical (15 differ in
  leading indentation only, 1 also in line breaks). With exact comparison, 12 of them no
  longer qualify, 2 split and 2 shorten (`sensitivity/outputs/whitespace_difference_kinds.csv`).
  A guard built on the frozen rule would also block some indentation-fixing retries.
- **An execution timeout ends the detected episode.** `EXECUTION TIMED OUT` after an
  edit is not a not-applied marker in the frozen rule, so the extractor closes the
  episode there; the trajectory itself does not necessarily end. The sample has 33 such observations; in 3 the
  same edit was repeated immediately before and after. In 2 of these the frozen rule
  counts one loop as two k ≥ 4 episodes (audit #03 is one half). The next rejection shows
  the same original code and line count, which indicates the timed-out edit was not
  applied, but the rest of the file is not displayed. Reading these timeouts as not
  applied gives 135 episodes and 130 missed.
- **A broken linter counts as a rejection.** In at least 1 of the 137 episodes (audit #12) the
  editor rejected the edit because the linter itself crashed. It counts under the frozen
  rule because the editor reported the edit as not applied.
- **Stuck agents that vary their edit are not counted.** The rule counts only consecutive
  identical edits on one file. In the human review, 6 of the 20 audited runs also contain
  stretches where the agent stays stuck on the same fix but alternates between two to four
  versions of it, refines it step by step, or switches the open file between attempts. None
  of those stretches reaches four identical attempts, so none is counted. The census
  undercounts stuck behaviour by an unmeasured amount (`review/blind/README.md`).
- **Extraction recall is unmeasured.** Only editor `edit` commands are candidate
  edits. Loops of shell writes, or of `create`, are not counted. Running a script
  between attempts is assumed not to change the target; a script that rewrites the
  target would be missed by the write check.
- **Precision is checked on a small sample.** The author's label-blinded review found all
  20 audited episodes fit the definitions (`review/audit_human.md`). That is 20 of 137
  episodes, the same 20 the model-assisted checks used, and the reviewer is the author,
  not an independent party.
- **Task-completion gains and real savings are unmeasured.** Blocking the fourth
  attempt might let some runs recover, or might not. Measuring that needs a replay of
  these tasks with the guard on.
- **Samples share tasks.** The two samples share no trajectories, but 690 tasks appear
  in both (different runs of the same issue).
- **Choices made in the earlier exploratory work**: the cutoff of 4 and the class
  itself were picked after inspecting the exploratory sample. The confirmatory sample
  is the test here, with the caveat in Method step 2: three ambiguities were resolved
  after an earlier confirmatory run had produced results. Under the resolved rule, 126 of
  that earlier run's 128 missed episodes match row for row.
- **"Existing check" is narrow in this harness.** The only hard stops are context,
  format and cost limits. The rejection message's "do not re-run" text is advice, not
  a check.

## Not a new idea

Blocking or flagging repeated actions is not novel. Agent frameworks already ship
loop or stuck detectors and step limits (for example, OpenHands has a stuck-loop
detector, and most frameworks cap the number of steps or turns). This repository
only measures how often one narrow, deterministic version of that check would have
fired in one public trace set, and what was logged after it would have fired.

## MAST-Data (exploratory, not reproduced here)

The earlier analysis also ran an exploratory census of MAST-Data (`mcemri/MAST-Data`,
revision `95118ac`): 1,642 rows, 1,537 unique logs, 14 trace labels; frameworks AG2,
AppWorld, ChatDev, HyperAgent, Magentic, MetaGPT and OpenManus. It found 13 failure
classes. None met the same kind of pass test: the largest classes were mostly caught,
e.g. missing Python module 82 events, 76 / 4 / 2 caught/missed/unclear. The one
mostly-missed class, missing valid Python handoff (0 / 24 / 0), had 24 events, below
the 40 threshold. That result is **exploratory and is not reproduced in this
repository**; see `inputs/ai-agent-failure-census.pdf`.

## Reproduce

Requirements: Python ≥ 3.10, `curl`, `shasum`, `make`, ~1.2 GB free disk.

```sh
git clone https://github.com/ams-belal/agent-failure-census.git
cd agent-failure-census
make all
```

`make all` creates `.venv` with the pinned `pyarrow`, downloads the 12 parquet shards
at the pinned revision and checks their sha256 (`scripts/shards.sha256`), and builds
the row index. It then draws both samples (asserting zero overlap), runs extraction on
both, writes all files in `results/`, regenerates `results/comparison.md`, and finally
runs `git diff --exit-code` on `data/samples/` and `results/` to confirm the outputs
match the committed ones. On the author's machine the run took about 7 minutes, almost
all of it download; processing takes under a minute.

Individual steps: `make data`, `make samples`, `make results`, `make compare`.
To read an episode: `make show ROW=train-00005-of-00012.parquet:1691 FROM=92 TO=100`.

## Files

```
src/census/sampling.py     row index, proportional sampling, overlap assertions
src/census/extract.py      edit parsing, episode extraction, outcome labels
src/census/pipeline.py     cutoff tables, missed-episode CSV, waste, audit list
src/census/compare.py      results/comparison.md
data/samples/              row IDs (+ trace sha256) of both samples, sampling summary
results/                   cutoff tables, episodes, missed_episodes_cutoff4.csv,
                           waste_summary.json, comparison.md, audit.md,
                           audit_ai_assisted.md (independent AI-assisted audit)
                           (*_exploratory files: same outputs for seed 42)
scripts/audit_ai_assisted.py  independent audit script (reads raw parquet only)
scripts/spot_check.py      human spot-check sheet and tally (review tooling only;
                           writes review/, never results/)
sensitivity/               post-hoc sensitivity analyses and outputs (not confirmatory)
review/                    independent model-assisted review and its adjudication;
                           human review: audit_human.md, verdicts CSV, and blind/
                           (answers recorded before unblinding, packet builder, key)
inputs/                    the earlier one-page PDF and missed-episode CSV
```

## Apply this method to your agents

This repository applies the method to public traces. The same method can be applied to
the logs of agents you operate:

- which failures recur, how often, and whether anything in your stack catches them;
- a rule frozen before testing and a confirmation on logs nobody has looked at, so a finding holds up;
- what each failure class costs in agent turns and tokens.

The code here parses SWE-agent editor commands. Another agent stack needs the
extraction adapted to its log format; the method (frozen definitions, pass criteria
set in advance, confirmation on unseen logs) carries over. Access, handling and
deletion of your logs are agreed in writing before any work starts.

Applying it to your agent can be scoped as part of an independent AI agent reliability
assessment (fixed fee, from USD 1,500 per agent or workflow). Contact: [ams.belal@gmail.com](mailto:ams.belal@gmail.com?subject=Agent%20failure%20census).
Enquiries are handled privately.

## Citation and credits

- SWE-agent trajectories: Nebius, `nebius/SWE-agent-trajectories` on Hugging Face,
  revision `68195a1450865274106246d0d0296a1d6807b88e`, CC-BY-4.0.
- MAST-Data: Cemri et al., "Why Do Multi-Agent LLM Systems Fail?", NeurIPS 2025;
  `mcemri/MAST-Data` on Hugging Face, CC-BY-4.0.

Full credits in `DATA_LICENSES.md`. To cite this repository: Ahmed Mohamed Sayed Belal, *Failure census of
public AI-agent traces: repeated identical edits*, 2026, GitHub.

## Repository notes

Commit author metadata was rewritten on 29 Nov 2026 to change the name and email only;
commit contents and dates are unchanged.
