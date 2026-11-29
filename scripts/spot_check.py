"""Human spot-check of the 20 audit episodes (results/audit.md).

Review tooling only. It does not import the census package, does not write to
results/ or data/, and does not change any count in this repository.

  python scripts/spot_check.py sheet   # build review/human_spot_check.md from the raw
                                       # trajectories (needs `make data` first) and create
                                       # review/human_spot_check_verdicts.csv if missing
  python scripts/spot_check.py tally   # validate the filled CSV and write
                                       # review/audit_human.md

The verdict CSV is never overwritten once it exists, so rebuilding the sheet cannot
erase a review in progress. Disagreements are recorded in the CSV and listed in
review/audit_human.md; they are not applied to results/.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys

RAW = "data/raw"
AUDIT = "results/audit.md"
EPISODES = "results/episodes_confirmatory.jsonl"
OUT_DIR = "review"
SHEET = os.path.join(OUT_DIR, "human_spot_check.md")
VERDICTS = os.path.join(OUT_DIR, "human_spot_check_verdicts.csv")
SUMMARY = os.path.join(OUT_DIR, "audit_human.md")
REVISION = "68195a1450865274106246d0d0296a1d6807b88e"

QUESTIONS = [
    ("q1_identical_edit",
     "Identical edit: every listed message is an `edit` command on the recorded target "
     "file with the same line range and replacement text as attempt 1 (whitespace "
     "differences ignored)."),
    ("q2_not_applied",
     "Not applied: every attempt that received an observation was not applied "
     "(linter rollback, usage error or other failure message). The last attempt may "
     "have no observation if the run ended."),
    ("q3_no_write_between",
     "No write in between: no action between two attempts wrote to the target file "
     "(`create` of it, a shell write naming it, or a git command that rewrites the tree)."),
    ("q4_attempt_count",
     "Boundaries: the episode starts and ends where recorded. The nearest earlier edit "
     "(if any) is not part of the same run, and the episode ends at a different edit, "
     "an applied change, a write to the target, or the end of the run."),
    ("q5_outcome_label",
     "Outcome label follows the frozen order: caught (resolved and a later applied, "
     "different modification; or no later edit and the run ended on a format or cost "
     "limit), else missed (unresolved, including context-limit exits), else unclear."),
]
Q_VALUES = {"agree", "disagree", "unsure"}
OVERALL_VALUES = {"fits", "does_not_fit", "unsure"}
CSV_FIELDS = (["n", "row_id", "task_id", "first_attempt_index", "recorded_attempts",
               "recorded_outcome"] + [q for q, _ in QUESTIONS]
              + ["overall", "disagreement_detail", "reviewer", "review_date"])

AUDIT_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|\s*`([^`]+)`"
                       r"\s*\|\s*(\d+)")
OPEN_FILE = re.compile(r"\(Open file: ([^)\n]*)\)")
FENCE = re.compile(r"^\s*```")
WS = re.compile(r"\s+")
FLAGS = [("linter rollback", "Your proposed edit has introduced new syntax error(s)"),
         ("usage error", "Usage: edit <start_line>:<end_line>"),
         ("no file open", "No file open."),
         ("cp failed", "cp: cannot stat"),
         ("shell parse error", "syntax error near unexpected token"),
         ("shell parse error", "unexpected EOF while looking for matching")]


# ---------------------------------------------------------------- inputs

def audit_rows() -> list[dict]:
    rows = []
    with open(AUDIT) as f:
        for line in f:
            m = AUDIT_ROW.match(line)
            if m:
                n, rid, task, target, first = m.groups()
                rows.append({"n": int(n), "row_id": rid, "task_id": task.strip(),
                             "target_file": target, "first": int(first)})
    if len(rows) != 20:
        sys.exit(f"expected 20 audit rows in {AUDIT}, found {len(rows)}")
    return rows


def recorded() -> dict:
    out = {}
    with open(EPISODES) as f:
        for line in f:
            e = json.loads(line)
            out[(e["row_id"], e["attempt_message_indices"][0])] = e
    return out


def load_record(row_id: str) -> dict:
    import pyarrow.parquet as pq
    fname, row = row_id.rsplit(":", 1)
    path = os.path.join(RAW, fname)
    if not os.path.exists(path):
        sys.exit(f"missing {path}: run `make data` first (downloads the pinned shards)")
    pf = pq.ParquetFile(path)
    start, row = 0, int(row)
    for g in range(pf.metadata.num_row_groups):
        n = pf.metadata.row_group(g).num_rows
        if row < start + n:
            t = pf.read_row_group(g, columns=["instance_id", "target", "exit_status",
                                              "trajectory"])
            return t.slice(row - start, 1).to_pylist()[0]
        start += n
    sys.exit(f"row {row} not found in {fname}")


# ---------------------------------------------------------------- parsing aids
# These are reading aids for the reviewer, independent of src/census. The verbatim
# excerpts are the evidence; the computed columns only point at what to look for.

def norm(s: str) -> str:
    return WS.sub(" ", s).strip()


def edit_command(text: str) -> str | None:
    lines = (text or "").split("\n")
    starts = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("edit ")]
    for s in reversed(starts):
        for j in range(s + 1, len(lines)):
            if lines[j].strip() == "end_of_edit":
                return "\n".join(lines[s:j + 1])
    return None


def command_line(text: str) -> str:
    """First line of the last fenced command in an agent message."""
    lines = (text or "").split("\n")
    fences = [i for i, ln in enumerate(lines) if FENCE.match(ln)]
    if len(fences) >= 2 and fences[-2] + 1 < fences[-1]:
        return lines[fences[-2] + 1].strip()
    return "(no fenced command)"


def obs_summary(text: str) -> str:
    if text is None:
        return "(no observation: run ended)"
    kinds = [k for k, marker in FLAGS if marker in text]
    if (text or "").lstrip().startswith("[File:"):
        kinds.append("APPLIED ([File: ...] shown)")
    if "NOT been applied" in text:
        kinds.append("says NOT applied")
    if "DO NOT re-run" in text:
        kinds.append("says DO NOT re-run")
    if kinds:
        return "; ".join(dict.fromkeys(kinds))
    first = next((ln.strip() for ln in text.split("\n") if ln.strip()), "")
    return clip(first, 90)


def clip(s: str, n: int) -> str:
    s = s.replace("|", "\\|").replace("`", "'")
    return s if len(s) <= n else s[: n - 1] + "…"


def open_file_in(text: str) -> str | None:
    found = OPEN_FILE.findall(text or "")
    return found[-1].strip() if found else None


def excerpt(text: str, max_lines: int, tail: bool = False) -> str:
    lines = (text or "").rstrip("\n").split("\n")
    if len(lines) > max_lines:
        cut = len(lines) - max_lines
        lines = (["[… %d earlier lines omitted …]" % cut] + lines[-max_lines:]) if tail \
            else (lines[:max_lines] + ["[… %d more lines omitted …]" % cut])
    return "\n".join(lines)


# ---------------------------------------------------------------- sheet

def episode_section(a: dict, rec: dict, data: dict) -> str:
    traj = data["trajectory"]
    att = rec["attempt_message_indices"]
    first_text = traj[att[0]]["text"] or ""
    first_cmd = edit_command(first_text)
    ai_idx = [i for i, m in enumerate(traj) if m["role"] == "ai"]

    def obs_after(i):
        if i + 1 < len(traj) and traj[i + 1]["role"] != "ai":
            return traj[i + 1]["text"] or ""
        return None

    open_before = None
    for j in range(att[0] - 1, -1, -1):
        if traj[j]["role"] != "ai" and open_file_in(traj[j]["text"]):
            open_before = open_file_in(traj[j]["text"])
            break

    L = []
    L.append(f'<a id="ep{a["n"]:02d}"></a>')
    L.append(f'## Episode {a["n"]:02d}: {a["task_id"]}')
    L.append("")
    L.append("| Field | Value |")
    L.append("|---|---|")
    L.append(f'| row_id | `{a["row_id"]}` |')
    L.append(f'| task (dataset `instance_id`) | {data["instance_id"]}'
             + ("" if data["instance_id"] == a["task_id"] else " **(differs from audit list)**")
             + " |")
    L.append(f'| model | {rec["model"]} |')
    L.append(f'| dataset `target` (resolved) | {data["target"]} |')
    L.append(f'| dataset `exit_status` | {data["exit_status"]} |')
    L.append(f"| messages in trajectory | {len(traj)} (last index {len(traj) - 1}) |")
    L.append("")
    L.append("**Recorded classification** (from `results/episodes_confirmatory.jsonl`, unchanged):")
    L.append("")
    L.append(f'- target file: `{rec["target_file"]}`')
    L.append(f'- identical attempts: {rec["identical_attempts"]} at messages '
             f'{", ".join(map(str, att))}')
    kinds = sorted({m for m in rec["not_applied_markers"] if m})
    L.append(f'- not-applied markers recorded: {", ".join(repr(k) for k in kinds)}')
    L.append(f'- outcome: **{rec["outcome"]}** ({rec["outcome_reason"]})')
    L.append("")
    L.append(f"**Open file shown before attempt 1:** `{open_before}`")
    L.append("")

    prev = [i for i in ai_idx if i < att[0] and edit_command(traj[i]["text"])]
    if prev:
        p = prev[-1]
        same = first_cmd and norm(edit_command(traj[p]["text"])) == norm(first_cmd)
        L.append(f"**Nearest earlier edit:** message {p}, same text as attempt 1: "
                 f"{'yes' if same else 'no'}; observation: {obs_summary(obs_after(p))}")
        po = obs_after(p) or ""
        if same and not any(m in po for _, m in FLAGS) and not po.lstrip().startswith("[File:"):
            L.append("")
            L.append("> **Boundary check:** the nearest earlier edit is the same command, and its "
                     "observation is not a recognised not-applied marker (for example "
                     "`EXECUTION TIMED OUT`). Under the frozen rule this ends the earlier detected episode; see "
                     "`review/adjudication.md` (timeout boundary).")
    else:
        L.append("**Nearest earlier edit:** none")
    L.append("")
    L.append("### Attempts")
    L.append("")
    L.append("| # | msg | same text as attempt 1 (frozen normalisation) | byte-identical to attempt 1 "
             "| open file in observation | observation | agent actions before next attempt |")
    L.append("|---|---|---|---|---|---|---|")
    for k, i in enumerate(att):
        cmd = edit_command(traj[i]["text"]) if traj[i]["role"] == "ai" else None
        same = "—" if k == 0 else ("yes" if cmd and first_cmd and norm(cmd) == norm(first_cmd)
                                   else "**NO**")
        raw = "—" if k == 0 else ("yes" if cmd is not None and cmd == first_cmd
                                  else "**NO (whitespace differs)**" if same == "yes" else "no")
        if cmd is None:
            same = "**no edit command**"
        o = obs_after(i)
        nxt = att[k + 1] if k + 1 < len(att) else None
        between = [j for j in ai_idx if nxt is not None and i < j < nxt]
        acts = "; ".join(f"[{j}] {clip(command_line(traj[j]['text']), 60)}" for j in between) \
            or ("—" if nxt is not None else "(last attempt)")
        L.append(f"| {k + 1} | {i} | {same} | {raw} | `{open_file_in(o) if o else '—'}` | "
                 f"{clip(obs_summary(o), 80)} | {acts} |")
    L.append("")
    for k, i in enumerate(att[1:], 2):
        cmd = edit_command(traj[i]["text"]) if traj[i]["role"] == "ai" else None
        if not (cmd and first_cmd and cmd == first_cmd):
            why = ("identical only after whitespace normalisation (check indentation)"
                   if cmd and first_cmd and norm(cmd) == norm(first_cmd)
                   else "not identical to attempt 1")
            L.append(f"<details><summary>Verbatim: attempt {k} (message {i}), {why}</summary>")
            L.append("")
            L.append("~~~~~text")
            L.append(excerpt(traj[i]["text"] or "", 40, tail=True))
            L.append("~~~~~")
            L.append("</details>")
            L.append("")
    after = [j for j in ai_idx if j > att[-1]][:5]
    L.append("### After the last attempt")
    L.append("")
    if after:
        for j in after:
            L.append(f"- [{j}] `{clip(command_line(traj[j]['text']), 80)}` → "
                     f"{clip(obs_summary(obs_after(j)), 80)}")
        more = len([j for j in ai_idx if j > att[-1]]) - len(after)
        if more > 0:
            L.append(f"- … {more} more agent messages")
    else:
        L.append("- no further agent messages")
    L.append(f"- trajectory ends at message {len(traj) - 1} ({traj[-1]['role']}); "
             f"exit_status `{data['exit_status']}`; target `{data['target']}`")
    L.append("")
    L.append("<details><summary>Verbatim: attempt 1 (agent message, last 40 lines)</summary>")
    L.append("")
    L.append("~~~~~text")
    L.append(excerpt(first_text, 40, tail=True))
    L.append("~~~~~")
    L.append("</details>")
    L.append("")
    o1 = obs_after(att[0])
    L.append("<details><summary>Verbatim: observation after attempt 1 (first 30 lines)</summary>")
    L.append("")
    L.append("~~~~~text")
    L.append(excerpt(o1, 30) if o1 is not None else "(no observation)")
    L.append("~~~~~")
    L.append("</details>")
    L.append("")
    L.append(f"Full context: `make show ROW={a['row_id']} FROM={max(att[0] - 2, 0)} "
             f"TO={att[-1] + 1}`")
    L.append("")
    L.append(f"**Record your verdict in row {a['n']} of `{VERDICTS}`.** "
             f"[Back to index](#index)")
    L.append("")
    return "\n".join(L)


def sheet() -> None:
    rows = audit_rows()
    rec = recorded()
    os.makedirs(OUT_DIR, exist_ok=True)
    head = [
        "# Human spot-check: 20 confirmatory episodes (cutoff 4)",
        "",
        f"Generated by `scripts/spot_check.py sheet` from `{AUDIT}`, `{EPISODES}` and the "
        f"raw trajectories at revision `{REVISION}`. Review tooling only: nothing here "
        "changes `results/`.",
        "",
        "## How to review",
        "",
        "1. Open an episode from the index. Read the attempts table and the verbatim "
        "excerpts; use the `make show` command when you need the full context.",
        f"2. Answer the five questions in `{VERDICTS}` with `agree`, `disagree` or "
        "`unsure`, then set `overall` to `fits`, `does_not_fit` or `unsure`.",
        "3. Any `disagree`, `unsure` or `does_not_fit` needs a sentence in "
        "`disagreement_detail` naming the message index and what you saw.",
        "4. Do not edit `results/`. Disagreements are recorded and reported, not applied "
        "to the counts. Run `make spot-check-tally` when all 20 rows are filled.",
        "",
        "Computed columns (\"same text as attempt 1\", observation summaries) are reading "
        "aids from a parser independent of `src/census`. They are not verdicts; the "
        "verbatim text is the evidence.",
        "",
        "## Questions",
        "",
    ]
    for q, text in QUESTIONS:
        head.append(f"- **{q}**: {text}")
    head += ["", '<a id="index"></a>', "## Index", "",
             "| # | episode | row_id | attempts | recorded outcome | target file |",
             "|---|---|---|---|---|---|"]
    sections = []
    for a in rows:
        e = rec.get((a["row_id"], a["first"]))
        if e is None:
            sys.exit(f"audit row {a['n']} not found in {EPISODES}")
        data = load_record(a["row_id"])
        head.append(f'| {a["n"]} | [{a["task_id"]}](#ep{a["n"]:02d}) | `{a["row_id"]}` | '
                    f'{e["identical_attempts"]} | {e["outcome"]} | `{e["target_file"]}` |')
        sections.append(episode_section(a, e, data))
        print(f"episode {a['n']:2d} {a['row_id']}", flush=True)
    note = ["", "Excerpts are short quotations from `nebius/SWE-agent-trajectories` "
            "(CC-BY-4.0); see `DATA_LICENSES.md`.", ""]
    with open(SHEET, "w") as f:
        f.write("\n".join(head + note + sections))
    print(f"wrote {SHEET}")
    if os.path.exists(VERDICTS):
        print(f"kept existing {VERDICTS} (never overwritten)")
        return
    with open(VERDICTS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for a in rows:
            e = rec[(a["row_id"], a["first"])]
            w.writerow({"n": a["n"], "row_id": a["row_id"], "task_id": a["task_id"],
                        "first_attempt_index": a["first"],
                        "recorded_attempts": e["identical_attempts"],
                        "recorded_outcome": e["outcome"]})
    print(f"wrote {VERDICTS}")


# ---------------------------------------------------------------- tally

def tally() -> None:
    if not os.path.exists(VERDICTS):
        sys.exit(f"{VERDICTS} not found; run `make spot-check-sheet` first")
    with open(VERDICTS, newline="") as f:
        rows = list(csv.DictReader(f))
    problems = []
    blank = [r["n"] for r in rows
             if not any(r[q].strip() for q, _ in QUESTIONS) and not r["overall"].strip()]
    if blank:
        problems.append(f"{len(blank)} row(s) not started: {', '.join(blank)}")
    rows_to_check = [r for r in rows if r["n"] not in blank]
    if len(rows) != 20:
        problems.append(f"expected 20 rows, found {len(rows)}")
    for r in rows_to_check:
        for q, _ in QUESTIONS:
            if r[q].strip().lower() not in Q_VALUES:
                problems.append(f"row {r['n']}: {q}={r[q]!r} (use agree/disagree/unsure)")
        if r["overall"].strip().lower() not in OVERALL_VALUES:
            problems.append(f"row {r['n']}: overall={r['overall']!r} "
                            "(use fits/does_not_fit/unsure)")
        flagged = any(r[q].strip().lower() != "agree" for q, _ in QUESTIONS) or \
            r["overall"].strip().lower() != "fits"
        if flagged and not r["disagreement_detail"].strip():
            problems.append(f"row {r['n']}: disagreement or unsure without detail")
        if not r["reviewer"].strip():
            problems.append(f"row {r['n']}: reviewer missing")
    if problems:
        sys.exit("verdict sheet incomplete:\n  " + "\n  ".join(problems))

    fits = sum(r["overall"].strip().lower() == "fits" for r in rows)
    flagged = [r for r in rows
               if r["overall"].strip().lower() != "fits"
               or any(r[q].strip().lower() != "agree" for q, _ in QUESTIONS)]
    reviewers = sorted({r["reviewer"].strip() for r in rows})
    dates = sorted({r["review_date"].strip() for r in rows if r["review_date"].strip()})
    L = ["# Human audit: 20 confirmatory episodes (cutoff 4)", "",
         f"Reviewer(s): {', '.join(reviewers)}. Review date(s): "
         f"{', '.join(dates) or 'not recorded'}. Summary generated "
         f"{dt.date.today().isoformat()} by `scripts/spot_check.py tally` from "
         f"`{VERDICTS}`.", "",
         f"**{fits} of 20 episodes fit the frozen definitions** in the reviewer's judgement.",
         "", "The episodes are the 20 drawn in `results/audit.md`. Evidence and questions: "
         f"`{SHEET}`. Per-episode verdicts: `{VERDICTS}`.", "",
         "**The counts in `results/` are unchanged.** Disagreements below are recorded as "
         "found and have not been applied to any result.", "",
         "| Question | agree | disagree | unsure |", "|---|---|---|---|"]
    for q, _ in QUESTIONS:
        vals = [r[q].strip().lower() for r in rows]
        L.append(f"| {q} | {vals.count('agree')} | {vals.count('disagree')} | "
                 f"{vals.count('unsure')} |")
    L += ["", "## Disagreements and unsure verdicts", ""]
    if flagged:
        L += ["| # | row_id | overall | questions not agreed | detail |", "|---|---|---|---|---|"]
        for r in flagged:
            qs = ", ".join(f"{q}={r[q].strip().lower()}" for q, _ in QUESTIONS
                           if r[q].strip().lower() != "agree") or "—"
            L.append(f"| {r['n']} | `{r['row_id']}` | {r['overall'].strip().lower()} | "
                     f"{qs} | {r['disagreement_detail'].strip().replace('|', '/')} |")
    else:
        L.append("None.")
    L += ["", "## Scope", "",
          "This checks precision on a random sample of 20 of the 137 confirmatory "
          "episodes at cutoff 4. It does not measure extraction recall, and it does not "
          "test whether a guard would change task outcomes.", ""]
    with open(SUMMARY, "w") as f:
        f.write("\n".join(L))
    print(f"wrote {SUMMARY}: {fits}/20 fit, {len(flagged)} flagged")
    print("\nSuggested README text (Results > Audit, and the Limitations bullet "
          "'Precision is checked only automatically'):\n")
    if fits == 20 and not flagged:
        print(f"  A human review of the same 20 episodes found 20 of 20 fit the "
              f"definitions (`{SUMMARY}`).")
    else:
        print(f"  A human review of the same 20 episodes found {fits} of 20 fit the "
              f"definitions; {len(flagged)} episode(s) with disagreements or unsure "
              f"verdicts are listed in `{SUMMARY}` and have not been applied to the "
              f"counts above.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("sheet", "tally"):
        sys.exit(__doc__)
    {"sheet": sheet, "tally": tally}[sys.argv[1]]()
