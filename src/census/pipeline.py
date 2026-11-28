"""Run extraction on a sample and write the result files."""
from __future__ import annotations

import csv
import json
import os
import random
import statistics
from collections import defaultdict

import pyarrow.parquet as pq

from .extract import Episode, extract

DATASET_REVISION = "68195a1450865274106246d0d0296a1d6807b88e"
CUTOFFS = range(2, 7)
FROZEN_CUTOFF = 4
MIN_EPISODES = 40
MIN_TASKS = 10
AUDIT_SEED = 20251129
AUDIT_N = 20


def load_sample(path: str) -> list[dict]:
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["row"] = int(r["row"])
    return rows


def iter_trajectories(raw_dir: str, sample: list[dict]):
    """Yield (sample_row, full parquet record) for each sampled row, shard by shard."""
    by_file = defaultdict(list)
    for r in sample:
        by_file[r["file"]].append(r)
    for fname in sorted(by_file):
        t = pq.read_table(os.path.join(raw_dir, fname),
                          columns=["instance_id", "model_name", "target",
                                   "exit_status", "trajectory"])
        for r in sorted(by_file[fname], key=lambda x: x["row"]):
            rec = t.slice(r["row"], 1).to_pylist()[0]
            assert rec["instance_id"] == r["instance_id"], r["row_id"]
            yield r, rec


def run_sample(raw_dir: str, sample_path: str):
    sample = load_sample(sample_path)
    episodes: list[Episode] = []
    trajs: dict[str, list] = {}
    for r, rec in iter_trajectories(raw_dir, sample):
        eps = extract(r["row_id"], rec["instance_id"], rec["model_name"],
                      rec["exit_status"], bool(rec["target"]), rec["trajectory"])
        if eps:
            trajs[r["row_id"]] = rec["trajectory"]
        episodes.extend(eps)
    return sample, episodes, trajs


def cutoff_table(episodes: list[Episode]) -> list[dict]:
    rows = []
    for k in CUTOFFS:
        eps = [e for e in episodes if len(e.attempts) >= k]
        c = sum(e.outcome == "caught" for e in eps)
        m = sum(e.outcome == "missed" for e in eps)
        u = sum(e.outcome == "unclear" for e in eps)
        tasks = len({e.instance_id for e in eps})
        share = m / (c + m) if (c + m) else None
        shape_ok = all(shape_check(e) for e in eps)
        crit = {
            "a_episodes_ge_40": len(eps) >= MIN_EPISODES,
            "b_tasks_ge_10": tasks >= MIN_TASKS,
            "c_missed_share_gt_50pct": share is not None and share > 0.5,
            "d_one_tool_shape": shape_ok,
        }
        rows.append({
            "cutoff_k": k, "episodes": len(eps), "distinct_tasks": tasks,
            "trajectories": len({e.row_id for e in eps}),
            "caught": c, "missed": m, "unclear": u,
            "missed_share_of_caught_plus_missed": None if share is None else round(share, 4),
            "missed_share_of_all_episodes": round(m / len(eps), 4) if eps else None,
            **{k2: ("pass" if v else "fail") for k2, v in crit.items()},
            "overall": "pass" if all(crit.values()) else "fail",
        })
    return rows


def shape_check(e: Episode) -> bool:
    """(d): every episode is a repeated identical edit on an unchanged file, i.e. it is
    blockable by one rule. True by construction; re-checked here from the record."""
    return (bool(e.target_file) and len(e.attempts) >= 2
            and all(m is not None for m in e.markers[:-1]))


def remaining(traj: list, after_index: int) -> tuple[int, int]:
    rest = traj[after_index + 1:]
    turns = sum(1 for m in rest if m.get("role") == "ai")
    chars = sum(len(m.get("text") or "") for m in rest)
    return turns, chars


def missed_rows(episodes: list[Episode], trajs: dict) -> list[dict]:
    out = []
    for e in episodes:
        if len(e.attempts) < FROZEN_CUTOFF or e.outcome != "missed":
            continue
        fourth = e.attempts[FROZEN_CUTOFF - 1]
        turns, chars = remaining(trajs[e.row_id], fourth)
        fname, row = e.row_id.rsplit(":", 1)
        out.append({
            "dataset_revision": DATASET_REVISION, "parquet_file": fname,
            "row_zero_based": int(row), "task_id": e.instance_id, "model": e.model,
            "target_file": e.target_file,
            "first_attempt_message_index_zero_based": e.attempts[0],
            "fourth_attempt_message_index_zero_based": fourth,
            "identical_attempts": len(e.attempts), "exit_status": e.exit_status,
            "remaining_logged_agent_turns": turns,
            "remaining_logged_characters": chars,
            "estimated_remaining_tokens_chars_div_4": round(chars / 4),
        })
    return out


def waste_summary(rows: list[dict], trajs: dict) -> dict:
    def stats(vals):
        if not vals:
            return None
        return {"median": statistics.median(vals), "total": sum(vals),
                "min": min(vals), "max": max(vals)}
    turns = [r["remaining_logged_agent_turns"] for r in rows]
    chars = [r["remaining_logged_characters"] for r in rows]
    toks = [r["chars_div_4"] for r in
            ({"chars_div_4": c / 4} for c in chars)]
    # Count overlapping segments once: per trajectory, the remainder after the
    # earliest fourth attempt covers every later episode's remainder.
    first4 = {}
    for r in rows:
        rid = f'{r["parquet_file"]}:{r["row_zero_based"]}'
        f = r["fourth_attempt_message_index_zero_based"]
        first4[rid] = min(f, first4.get(rid, f))
    dt, dc = 0, 0
    for rid, f in first4.items():
        t, c = remaining(trajs[rid], f)
        dt += t
        dc += c
    return {
        "scope": "missed episodes at cutoff 4; text logged after the fourth identical attempt",
        "missed_episodes": len(rows),
        "trajectories": len(first4),
        "agent_turns": stats(turns),
        "characters": stats(chars),
        "tokens_ESTIMATE_chars_div_4": stats(toks),
        "deduplicated_total_counting_overlaps_once": {
            "agent_turns": dt, "characters": dc, "tokens_ESTIMATE_chars_div_4": dc / 4},
        "note": ("Tokens are an estimate (characters / 4), not tokenizer counts. This is "
                 "text the agent produced or received after the guard would have fired; "
                 "it is not a measured saving. Savings need a replay with the guard on."),
    }


def episode_records(episodes: list[Episode]) -> list[dict]:
    return [{
        "row_id": e.row_id, "task_id": e.instance_id, "model": e.model,
        "target_file": e.target_file, "attempt_message_indices": e.attempts,
        "identical_attempts": len(e.attempts), "not_applied_markers": e.markers,
        "exit_status": e.exit_status, "resolved": e.resolved,
        "outcome": e.outcome, "outcome_reason": e.outcome_reason,
    } for e in episodes]


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", newline="") as f:
        if not rows:
            f.write("")
            return
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def audit_md(episodes: list[Episode], trajs: dict) -> str:
    pool = sorted((e for e in episodes if len(e.attempts) >= FROZEN_CUTOFF),
                  key=lambda e: (e.row_id, e.attempts[0]))
    picks = random.Random(AUDIT_SEED).sample(pool, min(AUDIT_N, len(pool)))
    lines = [
        "# Audit list: 20 confirmatory episodes (cutoff 4)",
        "",
        f"Drawn with `random.Random({AUDIT_SEED}).sample()` from the {len(pool)} "
        "confirmatory episodes with at least 4 identical attempts, sorted by "
        "(row ID, first attempt).",
        "",
        "**No manual review has been done.** The check column states what the "
        "extractor verified automatically for each episode. Please spot-check by "
        "opening the trajectory (`trajectory[i]` is the zero-based message index; "
        "`row_id` is `<parquet file>:<zero-based row>` at the pinned revision) and "
        "confirming that the listed messages are the same `edit` command on the same "
        "open file, that each observation before the next attempt says the edit was "
        "not applied, and that the outcome label follows from `target` and "
        "`exit_status`.",
        "",
        "Print one with: `make show ROW=<row_id> FROM=<first index> TO=<last index>`.",
        "",
        "| # | row_id | task | target file | attempt message indices | outcome | automated check |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, e in enumerate(picks, 1):
        idx = e.attempts
        shown = ", ".join(map(str, idx)) if len(idx) <= 8 else \
            ", ".join(map(str, idx[:6])) + f", … , {idx[-1]} ({len(idx)} total)"
        kinds = sorted({m for m in e.markers[:-1]})
        check = (f"{len(idx)} edits with identical whitespace-normalised text on the same "
                 f"open file; each of the first {len(idx) - 1} followed by "
                 + " / ".join(f"'{k}'" for k in kinds)
                 + f"; no write to the file in between; {e.outcome}: {e.outcome_reason}")
        lines.append(f"| {i} | `{e.row_id}` | {e.instance_id} | `{e.target_file}` | "
                     f"{shown} | {e.outcome} | {check} |")
    return "\n".join(lines) + "\n"


def main(raw_dir: str, samples_dir: str, results_dir: str, which: list[str]) -> None:
    os.makedirs(results_dir, exist_ok=True)
    names = {"exploratory": "exploratory_seed42.csv",
             "confirmatory": "confirmatory_seed7.csv"}
    for name in which:
        sample, episodes, trajs = run_sample(raw_dir, os.path.join(samples_dir, names[name]))
        table = cutoff_table(episodes)
        write_csv(os.path.join(results_dir, f"cutoff_table_{name}.csv"), table)
        with open(os.path.join(results_dir, f"episodes_{name}.jsonl"), "w") as f:
            for rec in episode_records(episodes):
                f.write(json.dumps(rec) + "\n")
        missed = missed_rows(episodes, trajs)
        suffix = "" if name == "confirmatory" else "_exploratory"
        write_csv(os.path.join(results_dir, f"missed_episodes_cutoff4{suffix}.csv"), missed)
        with open(os.path.join(results_dir, f"waste_summary{suffix}.json"), "w") as f:
            json.dump(waste_summary(missed, trajs), f, indent=2)
        if name == "confirmatory":
            with open(os.path.join(results_dir, "audit.md"), "w") as f:
                f.write(audit_md(episodes, trajs))
        k4 = next(r for r in table if r["cutoff_k"] == FROZEN_CUTOFF)
        print(f"[{name}] rows={len(sample)} episodes(k>=2)={len(episodes)} "
              f"k=4: {k4['episodes']} eps, {k4['distinct_tasks']} tasks, "
              f"C/M/U={k4['caught']}/{k4['missed']}/{k4['unclear']}, "
              f"overall={k4['overall']}", flush=True)
