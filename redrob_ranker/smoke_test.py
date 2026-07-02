#!/usr/bin/env python3
"""
smoke_test.py — quick correctness check before a real run.

Usage:
    python smoke_test.py --sample /path/to/sample_candidates.json

Runs the pipeline on a small sample, checks CSV structural validity
(monotonic score, unique ranks/ids, non-empty reasoning), and prints the
top few rows so you can eyeball whether the ranking looks sane before
spending 30s+ on the full 100K pool.
"""
import argparse
import csv
import json
import sys
import tempfile

from rank import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sample", required=True)
    p.add_argument("--top-n", type=int, default=None,
                    help="Defaults to min(sample size, 100)")
    args = p.parse_args()

    with open(args.sample) as f:
        n_candidates = len(json.load(f)) if args.sample.endswith(".json") else sum(1 for _ in f)

    top_n = args.top_n or min(n_candidates, 100)

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        out_path = tmp.name

    stats = run(args.sample, out_path, top_n=top_n)

    rows = list(csv.DictReader(open(out_path)))
    scores = [float(r["score"]) for r in rows]
    ranks = [int(r["rank"]) for r in rows]
    ids = [r["candidate_id"] for r in rows]

    checks = {
        "row count == top_n": len(rows) == top_n,
        "monotonic non-increasing score": all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1)),
        "ranks are 1..N with no gaps": ranks == list(range(1, len(ranks) + 1)),
        "unique candidate_ids": len(set(ids)) == len(ids),
        "all reasoning non-empty": all(r["reasoning"].strip() for r in rows),
    }

    print(f"\nSmoke test on {args.sample} ({n_candidates} candidates, top_n={top_n})")
    print(f"Stats: {stats}\n")
    ok = True
    for name, passed in checks.items():
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
        ok = ok and passed

    print("\nTop 5:")
    for r in rows[:5]:
        print(f"  #{r['rank']} {r['candidate_id']} score={r['score']}  {r['reasoning'][:100]}...")

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
