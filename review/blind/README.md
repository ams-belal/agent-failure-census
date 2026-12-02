# Blind human review of the 20 audit episodes

Label-blinded human verification of the 20 detected episodes in `results/audit.md`, by the project owner (Ahmed Mohamed Sayed Belal), 1–2 Dec 2026. It is not independent validation of the detector, and it does not measure recall.

## Result

| Check | Agreement with the record |
|---|---|
| Episode fits the frozen definitions | 20 of 20 |
| Same first and last attempt | 17 of 20 |
| Same outcome label | 19 of 20 |

All four differences were checked against the raw log after unblinding. All four are reviewer errors or the known timeout case; none is a detector error under the frozen rule.

| Audit # | Blind answer | Record | Resolution |
|---|---|---|---|
| 03 | msgs 88–112, 13 attempts | 100–112, 7 | msg 99 is `EXECUTION TIMED OUT`, which the frozen rule does not count as not-applied, so 88–98 and 100–112 are separate episodes. The reviewer merged across it without noting it. This is the disclosed timeout limitation (sensitivity variant T1). |
| 05 | starts at msg 62 | starts at 64 | msg 62 is `edit 124:124`, a different line range from `edit 124:126`. Reviewer error. |
| 13 | starts at msg 12 | starts at 20 | msgs 12, 16, 18 are a different edit from 14 and 20–90; msg 15 is a timeout. Reviewer error. |
| 20 | missed | unclear | The task resolved (`target` true) with no later applied change, so the frozen order gives unclear. Reviewer misapplied the outcome rule. |

Per-question verdicts: `review/human_spot_check_verdicts.csv`; summary: `review/audit_human.md`.

## What the reviewer found that the rule does not count

Recorded in the blind notes, not applied to any result:

- **Cycling and refinement.** In audit #01 and #08 the blind notes record the agent alternating between two to four versions of the same fix (#08: four versions over msgs 10–50). In #07 and #10 they record the agent refining one fix through several versions before settling on the repeated one; adjudication found two versions alternating in #13 (msgs 12–18). In #18 they record a second loop of one edit over msgs 34–122. The census splits it into six 3-attempt episodes because the agent keeps switching the open file between the target and a test script (`create`/`open`), and the editor applies the edit to whichever file is open. That split is correct under the rule. In all of these the agent stays stuck on the same problem, but the rule counts only consecutive identical edits on one file, so none of these stretches reaches 4. The census therefore undercounts stuck behaviour; extraction recall was already unmeasured.
- **Whitespace merging.** In #16 (a Python file) three attempts indented 4, 0 and 2 spaces are merged as identical; they are different code, and the agent was varying indentation rather than blindly repeating. In #15 (a grammar file) the indentation difference is likely harmless; in #17 one whitespace-only difference (msg 30) was noted but not assessed. This is the disclosed indentation limitation.

## How the blinding worked

- `build_packet.py` built the packet from the raw trajectories only: order shuffled (B01–B20), no row IDs, task names, recorded indices or labels. Each episode named one message inside it; the reviewer found both ends. Every message of the run was shown. Two hashes per command (as written, and whitespace-collapsed) were shown as reading aids.
- The key (`key.json`, seed 1892180087) was held outside the reviewer's reach until both answer files were committed: `answers_part1.csv` (committed 2026-12-01T17:44+02:00, sha256 `fd541ffe26635c94f45b53c048e70da92735e88de2440b760ffb19fd20ab50c1`) and `answers_part2.csv` (committed 2026-12-02T15:09+02:00, sha256 `0cb021c8491ca9bccbadeff04411d0db1adc32d0b57f11a9859b3dea81029b28`). The commit times are the author dates of the two "answers recorded before unblinding" commits.
- The reviewer had seen the aggregate outcome counts (19 missed, 1 unclear) before starting, not the per-episode labels.
- During the review Claude, which held the key, checked answers only for internal consistency (attempt count against the range, contradictions between answers) and answered questions about how the frozen rule applies to what the reviewer described. It did not disclose recorded values. Because it held the key, that guidance is a possible channel of influence.
- Episodes are the same 20 used by the AI-assisted audit and the Gemini review, under the same definitions. Agreement across these checks is therefore not independent of the definitions.

`B` to audit-number mapping is in `key.json`.
