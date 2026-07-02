#!/usr/bin/env python3
"""
rank.py — Redrob Hackathon: Intelligent Candidate Discovery & Ranking

Single command to reproduce the submission (per submission_spec.md 10.3):

    python rank.py --candidates ./candidates.jsonl --out ./submission.csv

Also accepts a gzipped file (candidates.jsonl.gz) or a pretty-printed JSON
array (e.g. sample_candidates.json, useful for local smoke-testing).

Architecture: Gate -> Score -> Rank.
  1. GATE  (gating.py):  hard JD disqualifiers + honeypot exclusion.
  2. SCORE (scoring.py):  weighted composite fit score x behavioral modifier.
  3. RANK  (this file):  top-100 selection via bounded heap, deterministic
     tie-break (score desc, then candidate_id asc), reasoning generation,
     CSV write, and a self-check against the official validator's rules.

Deliberately rule-based over structured + free-text features rather than an
embedding/LLM call per candidate: the compute budget (CPU-only, 5 min,
16GB, no network) rules out per-candidate LLM re-ranking at 100K scale, and
a transparent scorer is also what's actually defensible in a Stage 5
interview.
"""
import argparse
import csv
import gzip
import heapq
import json
import sys
import time

import features as feat_mod
import gating
import reasoning as reasoning_mod
import scoring

TOP_N = 100


def _open_candidates(path):
    """Yields raw candidate dicts from .jsonl, .jsonl.gz, or a JSON array file."""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        first_char = None
        while first_char in (None, ""):
            pos = f.tell()
            chunk = f.read(1)
            if chunk == "":
                return
            if chunk.strip():
                first_char = chunk
                f.seek(pos)
                break

        if first_char == "[":
            data = json.load(f)
            for rec in data:
                yield rec
        else:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                yield json.loads(line)


class _Entry:
    """Wraps a scored candidate for the bounded heap with the submission's
    exact tie-break rule baked into comparisons: higher score wins; on a
    tie, lower candidate_id wins. heapq is a min-heap, so __lt__ here means
    'is worse than' -- the heap root (smallest) is always the first to be
    evicted when a better candidate arrives.
    """
    __slots__ = ("score", "id_num", "feat", "components", "modifier", "gate_reasons", "rounded_score")

    def __init__(self, score, id_num, feat, components, modifier, gate_reasons):
        self.score = score
        self.id_num = id_num
        self.feat = feat
        self.components = components
        self.modifier = modifier
        self.gate_reasons = gate_reasons

    def __lt__(self, other):
        if self.score != other.score:
            return self.score < other.score
        # equal score: the one with the *larger* candidate_id is worse
        # (should be evicted first), matching "tie-break candidate_id asc".
        return self.id_num > other.id_num


def _id_num(candidate_id):
    try:
        return int(candidate_id.split("_")[1])
    except (IndexError, ValueError, AttributeError):
        return 10**9


def run(candidates_path, out_path, top_n=TOP_N, verbose=True):
    t0 = time.time()
    primary_heap = []   # gated-in candidates
    backfill_heap = []  # gated-out (but not honeypot) -- used only if primary < top_n
    n_seen = 0
    n_honeypot = 0
    n_gated = 0

    for raw in _open_candidates(candidates_path):
        n_seen += 1
        feat = feat_mod.extract_features(raw)
        eligible, reasons = gating.apply_gates(feat)

        if feat["is_honeypot"]:
            n_honeypot += 1
            continue  # honeypots are never eligible for backfill either

        score, components, modifier = scoring.score_candidate(feat)
        entry = _Entry(score, _id_num(feat["candidate_id"]), feat, components, modifier, reasons)

        if eligible:
            if len(primary_heap) < top_n:
                heapq.heappush(primary_heap, entry)
            elif entry > primary_heap[0]:
                heapq.heapreplace(primary_heap, entry)
        else:
            n_gated += 1
            if len(backfill_heap) < top_n:
                heapq.heappush(backfill_heap, entry)
            elif entry > backfill_heap[0]:
                heapq.heapreplace(backfill_heap, entry)

    pool = list(primary_heap)
    used_backfill = 0
    if len(pool) < top_n:
        needed = top_n - len(pool)
        backfill_sorted = sorted(backfill_heap, key=lambda e: (-e.score, e.id_num))
        pool.extend(backfill_sorted[:needed])
        used_backfill = min(needed, len(backfill_sorted))

    pool.sort(key=lambda e: (-e.score, e.id_num))
    pool = pool[:top_n]

    if len(pool) < top_n:
        raise RuntimeError(
            f"Only {len(pool)} eligible candidates found (need {top_n}). "
            f"Check input file: saw {n_seen} candidates, {n_honeypot} honeypots, {n_gated} gated."
        )

    # Re-sort on the *rounded* score (with candidate_id-ascending tie-break)
    # rather than the raw score. Rounding can merge two distinct raw scores
    # into the same displayed value; the spec's tie-break rule applies to
    # what's in the CSV, not to internal precision, so sorting by raw score
    # and rounding afterward can produce a rounded tie that isn't in
    # candidate_id order.
    for e in pool:
        e.rounded_score = round(e.score, 4)
    pool.sort(key=lambda e: (-e.rounded_score, e.id_num))
    rounded = [e.rounded_score for e in pool]
    # Belt-and-suspenders re-assertion of the non-increasing requirement.
    for i in range(1, len(rounded)):
        if rounded[i] > rounded[i - 1]:
            rounded[i] = rounded[i - 1]

    n_top, n_mid = 15, 70
    rows = []
    for i, e in enumerate(pool):
        rank = i + 1
        band = "top" if rank <= n_top else ("mid" if rank <= n_mid else "tail")
        reason_text = reasoning_mod.build_reasoning(e.feat, rank, rounded[i], band)
        if used_backfill and e.gate_reasons:
            reason_text += f" (Note: passed gate override due to pool size -- {'; '.join(e.gate_reasons)})"
        rows.append((e.feat["candidate_id"], rank, f"{rounded[i]:.4f}", reason_text))

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["candidate_id", "rank", "score", "reasoning"])
        w.writerows(rows)

    elapsed = time.time() - t0
    if verbose:
        print(f"Processed {n_seen} candidates in {elapsed:.1f}s "
              f"({n_honeypot} honeypots excluded, {n_gated} gated candidates seen, "
              f"{used_backfill} backfilled into top-{top_n} due to pool size).",
              file=sys.stderr)
        print(f"Wrote {out_path}", file=sys.stderr)

    return {
        "n_seen": n_seen,
        "n_honeypot": n_honeypot,
        "n_gated": n_gated,
        "used_backfill": used_backfill,
        "elapsed_seconds": elapsed,
        "out_path": out_path,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--candidates", required=True, help="Path to candidates.jsonl / .jsonl.gz / JSON array")
    p.add_argument("--out", required=True, help="Path to write the ranked submission CSV")
    p.add_argument("--top-n", type=int, default=TOP_N)
    args = p.parse_args()
    run(args.candidates, args.out, top_n=args.top_n)


if __name__ == "__main__":
    main()
