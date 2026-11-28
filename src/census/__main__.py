"""CLI: python -m census {sample,run,compare,show} ..."""
import argparse

from . import pipeline, sampling


def main() -> None:
    ap = argparse.ArgumentParser(prog="census")
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--cache", default="data/cache")
    ap.add_argument("--samples", default="data/samples")
    ap.add_argument("--results", default="results")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample")
    r = sub.add_parser("run")
    r.add_argument("which", nargs="+", choices=["exploratory", "confirmatory"])
    sub.add_parser("compare")
    s = sub.add_parser("show")
    s.add_argument("row_id")
    s.add_argument("--from", dest="lo", type=int, default=0)
    s.add_argument("--to", dest="hi", type=int, default=None)
    a = ap.parse_args()
    if a.cmd == "sample":
        import json
        print(json.dumps(sampling.main(a.raw, a.cache, a.samples), indent=2))
    elif a.cmd == "run":
        pipeline.main(a.raw, a.samples, a.results, a.which)
    elif a.cmd == "compare":
        from . import compare
        compare.main(a.results, "inputs", a.raw, a.samples)
    elif a.cmd == "show":
        show(a.raw, a.row_id, a.lo, a.hi)


def show(raw: str, row_id: str, lo: int, hi: int | None) -> None:
    import os
    import pyarrow.parquet as pq
    fname, row = row_id.rsplit(":", 1)
    t = pq.read_table(os.path.join(raw, fname), columns=["instance_id", "target",
                                                         "exit_status", "trajectory"])
    rec = t.slice(int(row), 1).to_pylist()[0]
    print(f"# {row_id} {rec['instance_id']} target={rec['target']} "
          f"exit_status={rec['exit_status']} messages={len(rec['trajectory'])}")
    traj = rec["trajectory"]
    for i in range(lo, min(len(traj), (hi if hi is not None else len(traj) - 1) + 2)):
        m = traj[i]
        print(f"\n===== [{i}] {m['role']} =====")
        print(m["text"] or "")


if __name__ == "__main__":
    main()
