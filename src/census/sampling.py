"""Build a row index of the pinned dataset and draw the two samples.

Row ID: "<parquet file name>:<zero-based row within that file>". The dataset has no
native ID column, and instance_id is not unique (many trajectories per task).

Sampling method (both samples):
  * proportional by model_name, without replacement;
  * per-model sizes by the largest-remainder (Hamilton) method, ties broken by
    model name;
  * one random.Random(seed) generator; models visited in sorted name order; within a
    model, candidate rows sorted by (file, row) and drawn with rng.sample().

Exploratory: seed 42 over all 80,036 rows.
Confirmatory: seed 7 over the rows left after removing (a) every exploratory row ID
and (b) every row whose trajectory content is byte-identical to an exploratory
trajectory. Allocation uses the model counts of that remaining pool.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
import os
import random
from collections import Counter, defaultdict

import pyarrow.parquet as pq

SAMPLE_SIZE = 2000
EXPLORATORY_SEED = 42
CONFIRMATORY_SEED = 7
INDEX_FIELDS = ["row_id", "file", "row", "instance_id", "model", "target",
                "exit_status", "content_sha256"]


def trajectory_hash(traj: list) -> str:
    """sha256 of the canonical JSON of the full trajectory (all messages, all fields)."""
    blob = json.dumps(traj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def shard_files(raw_dir: str) -> list[str]:
    files = sorted(glob.glob(os.path.join(raw_dir, "train-*.parquet")))
    if len(files) != 12:
        raise SystemExit(f"expected 12 parquet shards in {raw_dir}, found {len(files)}")
    return files


def build_index(raw_dir: str, out_path: str) -> list[dict]:
    if os.path.exists(out_path):
        with open(out_path, newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            r["row"] = int(r["row"])
        return rows
    rows = []
    for path in shard_files(raw_dir):
        name = os.path.basename(path)
        t = pq.read_table(path, columns=["instance_id", "model_name", "target",
                                         "exit_status", "trajectory"])
        ids = t.column("instance_id").to_pylist()
        models = t.column("model_name").to_pylist()
        targets = t.column("target").to_pylist()
        statuses = t.column("exit_status").to_pylist()
        trajs = t.column("trajectory")
        for i in range(t.num_rows):
            rows.append({
                "row_id": f"{name}:{i}", "file": name, "row": i,
                "instance_id": ids[i], "model": models[i], "target": targets[i],
                "exit_status": statuses[i],
                "content_sha256": trajectory_hash(trajs[i].as_py()),
            })
        print(f"indexed {name}: {t.num_rows} rows", flush=True)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def allocate(counts: dict[str, int], n: int) -> dict[str, int]:
    """Largest-remainder proportional allocation of n across models."""
    total = sum(counts.values())
    quotas = {m: n * c / total for m, c in counts.items()}
    alloc = {m: int(q) for m, q in quotas.items()}
    short = n - sum(alloc.values())
    order = sorted(counts, key=lambda m: (-(quotas[m] - alloc[m]), m))
    for m in order[:short]:
        alloc[m] += 1
    return alloc


def draw(pool: list[dict], n: int, seed: int) -> tuple[list[dict], dict[str, int]]:
    by_model: dict[str, list[dict]] = defaultdict(list)
    for r in pool:
        by_model[r["model"]].append(r)
    alloc = allocate({m: len(v) for m, v in by_model.items()}, n)
    rng = random.Random(seed)
    chosen = []
    for m in sorted(by_model):
        cands = sorted(by_model[m], key=lambda r: (r["file"], r["row"]))
        chosen.extend(rng.sample(cands, alloc[m]))
    chosen.sort(key=lambda r: (r["file"], r["row"]))
    return chosen, alloc


def write_sample(rows: list[dict], path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
        w.writeheader()
        w.writerows(rows)


def main(raw_dir: str, cache_dir: str, samples_dir: str) -> dict:
    index = build_index(raw_dir, os.path.join(cache_dir, "index.csv"))
    assert len(index) == 80036, len(index)
    assert len({r["row_id"] for r in index}) == len(index)

    explo, explo_alloc = draw(index, SAMPLE_SIZE, EXPLORATORY_SEED)

    explo_ids = {r["row_id"] for r in explo}
    explo_hashes = {r["content_sha256"] for r in explo}
    pool = [r for r in index
            if r["row_id"] not in explo_ids and r["content_sha256"] not in explo_hashes]
    conf, conf_alloc = draw(pool, SAMPLE_SIZE, CONFIRMATORY_SEED)

    # Hard guarantees.
    conf_ids = {r["row_id"] for r in conf}
    conf_hashes = {r["content_sha256"] for r in conf}
    assert len(explo_ids) == SAMPLE_SIZE and len(conf_ids) == SAMPLE_SIZE
    assert not (explo_ids & conf_ids), "row-ID overlap between samples"
    assert not (explo_hashes & conf_hashes), "trace-content overlap between samples"

    os.makedirs(samples_dir, exist_ok=True)
    write_sample(explo, os.path.join(samples_dir, "exploratory_seed42.csv"))
    write_sample(conf, os.path.join(samples_dir, "confirmatory_seed7.csv"))

    dup_groups = Counter(r["content_sha256"] for r in index)
    summary = {
        "population_rows": len(index),
        "population_by_model": dict(sorted(Counter(r["model"] for r in index).items())),
        "population_rows_with_duplicate_content": sum(c for c in dup_groups.values() if c > 1),
        "exploratory": {
            "seed": EXPLORATORY_SEED, "rows": len(explo), "by_model": explo_alloc,
            "distinct_tasks": len({r["instance_id"] for r in explo}),
            "distinct_contents": len(explo_hashes),
        },
        "confirmatory": {
            "seed": CONFIRMATORY_SEED, "rows": len(conf), "by_model": conf_alloc,
            "pool_rows": len(pool),
            "pool_rows_removed_for_duplicate_content_only": len(index) - len(explo_ids) - len(pool),
            "distinct_tasks": len({r["instance_id"] for r in conf}),
            "distinct_contents": len(conf_hashes),
        },
        "overlap_row_ids": len(explo_ids & conf_ids),
        "overlap_trace_content": len(explo_hashes & conf_hashes),
        "tasks_in_both_samples": len({r["instance_id"] for r in explo}
                                     & {r["instance_id"] for r in conf}),
    }
    with open(os.path.join(samples_dir, "sampling_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    return summary
