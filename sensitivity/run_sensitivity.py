"""POST-HOC SENSITIVITY ANALYSIS. Not a confirmatory experiment.

Re-runs the frozen extractor (src/census, unmodified) on the existing confirmatory
sample (seed 7) under alternative definitions that were chosen AFTER the confirmatory
results and an independent review were seen:

  Whitespace (identity of two edit commands)
    W0_frozen  every whitespace run -> one space, ends stripped (the frozen rule)
    W1_indent  leading indentation of each line kept exactly; other whitespace runs
               -> one space; trailing whitespace per line removed; line endings -> \\n
    W2_exact   command text compared exactly; only line endings normalised to \\n
  Timeout (an edit whose observation is "EXECUTION TIMED OUT")
    T0_frozen  not a not-applied marker: the detected episode ends there (not
               necessarily the agent's trajectory)
    T1_merge   counted as not applied: the run continues across the timeout
    T2_gated   counted as not applied only when the next identical attempt's rejection
               shows the same "original code before your edit" window and the same total
               line count as the rejection before the timeout (visible-evidence gate;
               the rest of the file is not displayed, so this is still an inference)

Variants are applied by replacing module-level names in census.extract at run time
(normalize_ws, REJECTION_MARKERS). Nothing under src/, data/ or results/ is written.
W0_T0 must reproduce results/ exactly; the script stops if it does not.

Usage (from the repository root, after `make data`):
  python -I sensitivity/run_sensitivity.py [--raw data/raw] [--out sensitivity/outputs]
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "src"))

from census import extract as X          # noqa: E402  (frozen code, not modified)
from census import pipeline as P         # noqa: E402

TIMEOUT = "EXECUTION TIMED OUT"
GATE_SENTINEL = "[[POSTHOC_SENSITIVITY_TIMEOUT_GATED]]"   # in-memory only
FROZEN_MARKERS = X.REJECTION_MARKERS
FROZEN_NORM = X.normalize_ws
WS = re.compile(r"\s+")
LEAD = re.compile(r"^[ \t]*")


def norm_indent(s: str) -> str:
    out = []
    for line in s.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        lead = LEAD.match(line).group(0)
        out.append(lead + WS.sub(" ", line[len(lead):]).rstrip())
    return "\n".join(out).strip("\n")


def norm_exact(s: str) -> str:
    return s.replace("\r\n", "\n").replace("\r", "\n")


W = {"W0_frozen": FROZEN_NORM, "W1_indent": norm_indent, "W2_exact": norm_exact}
T = ("T0_frozen", "T1_merge", "T2_gated")

ORIG_BLOCK = re.compile(r"This is the original code before your edit\n-+\n(.*?)\n-+\n", re.S)


def original_window(obs: str) -> str | None:
    m = ORIG_BLOCK.search(obs or "")
    return m.group(1) if m else None


def load(raw: str, samples: str) -> list[tuple[dict, dict]]:
    sample = P.load_sample(os.path.join(samples, "confirmatory_seed7.csv"))
    return list(P.iter_trajectories(raw, sample))


def timeout_instances(rows) -> list[dict]:
    """Every edit action in the sample whose observation is an execution timeout."""
    out = []
    for r, rec in rows:
        traj = rec["trajectory"]
        acts = X.actions_of(traj)
        edits = [a for a in acts if a.verb == "edit"]
        for k, a in enumerate(edits):
            if TIMEOUT not in a.observation:
                continue
            prev = edits[k - 1] if k > 0 else None
            nxt = edits[k + 1] if k + 1 < len(edits) else None
            n = FROZEN_NORM(a.command)
            same_prev = bool(prev and prev.open_file == a.open_file and FROZEN_NORM(prev.command) == n)
            same_next = bool(nxt and nxt.open_file == a.open_file and FROZEN_NORM(nxt.command) == n)
            prev_rej = bool(prev and X.is_rejected(prev.observation))
            # write between the timed-out attempt and the next identical attempt?
            between = [b for b in acts if nxt and a.msg_index < b.msg_index < nxt.msg_index]
            write_between = any(a.open_file and X.modifies_target(b, a.open_file) for b in between)
            w_before = original_window(prev.observation) if prev else None
            w_after = original_window(nxt.observation) if nxt else None
            gate = bool(same_next and not write_between and w_before and w_after
                        and w_before == w_after and X.is_rejected(nxt.observation))
            out.append({
                "row_id": r["row_id"], "task_id": rec["instance_id"],
                "timeout_obs_index": a.msg_index + 1, "edit_index": a.msg_index,
                "open_file": a.open_file, "identical_to_previous_edit": same_prev,
                "previous_edit_rejected": prev_rej, "identical_to_next_edit": same_next,
                "next_edit_index": nxt.msg_index if nxt else None,
                "next_edit_rejected": bool(nxt and X.is_rejected(nxt.observation)),
                "write_between": write_between,
                "visible_window_and_line_count_match": bool(w_before and w_after and w_before == w_after),
                "boundary_pattern": same_prev and prev_rej and same_next,
                "gate_passes": gate,
            })
    return out


def run_variant(rows, wname: str, tname: str, gated: set) -> tuple[list, dict]:
    X.normalize_ws = W[wname]
    X.REJECTION_MARKERS = FROZEN_MARKERS
    if tname == "T1_merge":
        X.REJECTION_MARKERS = FROZEN_MARKERS + (TIMEOUT,)
    elif tname == "T2_gated":
        X.REJECTION_MARKERS = FROZEN_MARKERS + (GATE_SENTINEL,)
    episodes, trajs = [], {}
    try:
        for r, rec in rows:
            traj = rec["trajectory"]
            if tname == "T2_gated":
                keys = [i for (rid, i) in gated if rid == r["row_id"]]
                if keys:
                    traj = copy.deepcopy(traj)
                    for i in keys:
                        traj[i]["text"] = (traj[i]["text"] or "") + "\n" + GATE_SENTINEL
            eps = X.extract(r["row_id"], rec["instance_id"], rec["model_name"],
                            rec["exit_status"], bool(rec["target"]), traj)
            if eps:
                trajs[r["row_id"]] = rec["trajectory"]   # originals for waste counts
            episodes.extend(eps)
    finally:
        X.normalize_ws = FROZEN_NORM
        X.REJECTION_MARKERS = FROZEN_MARKERS
    return episodes, trajs


def summarise(episodes, trajs) -> dict:
    table = P.cutoff_table(episodes)
    k4 = next(r for r in table if r["cutoff_k"] == P.FROZEN_CUTOFF)
    missed = P.missed_rows(episodes, trajs)
    waste = P.waste_summary(missed, trajs)
    return {"k4": k4, "waste": waste, "records": P.episode_records(episodes)}


def key(rec):
    return (rec["row_id"], rec["attempt_message_indices"][0])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.path.join(REPO, "data/raw"))
    ap.add_argument("--samples", default=os.path.join(REPO, "data/samples"))
    ap.add_argument("--results", default=os.path.join(REPO, "results"))
    ap.add_argument("--out", default=os.path.join(HERE, "outputs"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    rows = load(a.raw, a.samples)
    print(f"loaded {len(rows)} confirmatory trajectories", flush=True)

    tos = timeout_instances(rows)
    gated = {(t["row_id"], t["timeout_obs_index"]) for t in tos if t["gate_passes"]}
    with open(os.path.join(a.out, "timeout_instances.csv"), "w", newline="") as f:
        if tos:
            w = csv.DictWriter(f, fieldnames=list(tos[0]))
            w.writeheader()
            w.writerows(tos)

    results = {}
    for wname in W:
        for tname in T:
            eps, trajs = run_variant(rows, wname, tname, gated)
            results[(wname, tname)] = summarise(eps, trajs)
            k4 = results[(wname, tname)]["k4"]
            print(f"{wname} {tname}: k4 eps={k4['episodes']} runs={k4['trajectories']} "
                  f"C/M/U={k4['caught']}/{k4['missed']}/{k4['unclear']}", flush=True)

    # Baseline must reproduce the committed results exactly.
    base = results[("W0_frozen", "T0_frozen")]
    with open(os.path.join(a.results, "episodes_confirmatory.jsonl")) as f:
        committed = [json.loads(l) for l in f]
    with open(os.path.join(a.results, "waste_summary.json")) as f:
        committed_waste = json.load(f)
    if base["records"] != committed or base["waste"] != committed_waste:
        sys.exit("BASELINE MISMATCH: W0_frozen/T0_frozen does not reproduce results/")
    print("baseline W0_frozen/T0_frozen reproduces results/ exactly", flush=True)

    # Summary table
    summary = []
    for (wname, tname), res in results.items():
        k4, ws = res["k4"], res["waste"]
        cm = k4["caught"] + k4["missed"]
        summary.append({
            "variant": f"{wname}+{tname}", "whitespace": wname, "timeout": tname,
            "runs_with_k4_episode": k4["trajectories"],
            "runs_share_of_2000": round(k4["trajectories"] / 2000, 4),
            "episodes_k4": k4["episodes"], "distinct_tasks_k4": k4["distinct_tasks"],
            "caught": k4["caught"], "missed": k4["missed"], "unclear": k4["unclear"],
            "missed_rate": f"{k4['missed']}/{cm}" if cm else "n/a",
            "missed_rate_pct": round(100 * k4["missed"] / cm, 1) if cm else None,
            "frozen_test_pass": k4["overall"],
            "missed_trajectories": ws["trajectories"],
            "waste_turns_total": ws["agent_turns"]["total"],
            "waste_turns_median": ws["agent_turns"]["median"],
            "waste_chars_total": ws["characters"]["total"],
            "waste_tokens_est_total": ws["tokens_ESTIMATE_chars_div_4"]["total"],
            "waste_dedup_turns": ws["deduplicated_total_counting_overlaps_once"]["agent_turns"],
            "waste_dedup_chars": ws["deduplicated_total_counting_overlaps_once"]["characters"],
        })
    with open(os.path.join(a.out, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    # Episode-level differences vs the frozen baseline (k >= 4 only)
    def k4set(res):
        return {key(r): r for r in res["records"] if r["identical_attempts"] >= P.FROZEN_CUTOFF}
    b4 = k4set(base)
    diffs = []
    for (wname, tname), res in results.items():
        if (wname, tname) == ("W0_frozen", "T0_frozen"):
            continue
        v4 = k4set(res)
        for k in sorted(set(b4) | set(v4)):
            if k in b4 and k in v4 and b4[k]["identical_attempts"] == v4[k]["identical_attempts"] \
                    and b4[k]["outcome"] == v4[k]["outcome"]:
                continue
            diffs.append({
                "variant": f"{wname}+{tname}", "row_id": k[0], "first_attempt": k[1],
                "frozen_attempts": b4[k]["identical_attempts"] if k in b4 else "",
                "frozen_outcome": b4[k]["outcome"] if k in b4 else "",
                "variant_attempts": v4[k]["identical_attempts"] if k in v4 else "",
                "variant_outcome": v4[k]["outcome"] if k in v4 else "",
                "change": ("dropped" if k not in v4 else "added" if k not in b4 else "changed"),
            })
    with open(os.path.join(a.out, "episode_diffs_k4.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["variant", "row_id", "first_attempt",
                                          "frozen_attempts", "frozen_outcome",
                                          "variant_attempts", "variant_outcome", "change"])
        w.writeheader()
        w.writerows(diffs)

    # Audit-sample reconciliation (447 observed rejections)
    audit = P.audit_md  # noqa: F841  (selection is reproduced from results/audit.md below)
    picks = []
    with open(os.path.join(a.results, "audit.md")) as f:
        for line in f:
            m = re.match(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|[^|]*\|[^|]*\|\s*(\d+)", line)
            if m:
                picks.append((m.group(2), int(m.group(3))))
    byrow = {r["row_id"]: rec for r, rec in rows}
    recon = {"attempts": 0, "observed": 0, "unobserved_final": 0, "syntax_check_rejections": 0,
             "rejections_with_do_not_rerun": 0, "timeouts_inside_episodes": 0}
    for rid, first in picks:
        e = next(r for r in base["records"] if key(r) == (rid, first))
        traj = byrow[rid]["trajectory"]
        for i in e["attempt_message_indices"]:
            recon["attempts"] += 1
            if i + 1 < len(traj) and traj[i + 1]["role"] != "ai":
                obs = traj[i + 1]["text"] or ""
                recon["observed"] += 1
                if "Your proposed edit has introduced new syntax error(s)" in obs:
                    recon["syntax_check_rejections"] += 1
                if "DO NOT re-run the same failed edit command" in obs:
                    recon["rejections_with_do_not_rerun"] += 1
                if TIMEOUT in obs:
                    recon["timeouts_inside_episodes"] += 1
            else:
                recon["unobserved_final"] += 1
    with open(os.path.join(a.out, "audit_sample_reconciliation.json"), "w") as f:
        json.dump(recon, f, indent=2)

    # Linter-crash rejections among frozen k>=4 episodes (disclosure count only)
    crash = 0
    for r in base["records"]:
        if r["identical_attempts"] < P.FROZEN_CUTOFF:
            continue
        traj = byrow[r["row_id"]]["trajectory"]
        if any(i + 1 < len(traj) and "'FlakesChecker' object has no attribute" in (traj[i + 1]["text"] or "")
               for i in r["attempt_message_indices"]):
            crash += 1
    with open(os.path.join(a.out, "notes.json"), "w") as f:
        json.dump({"k4_episodes_with_flake8_internal_crash_rejection": crash,
                   "timeout_edit_observations_in_sample": len(tos),
                   "timeout_boundary_pattern_instances": sum(t["boundary_pattern"] for t in tos),
                   "timeout_gate_passes": len(gated)}, f, indent=2)
    print("done", flush=True)


if __name__ == "__main__":
    main()
