"""Evaluation: hit-rate of retrieval against a 20-question set (eval_questions.json).

Usage:
    python eval.py [--k 3] [--topn 10] [--rerank] [--json out.json]

Reports hit@1 / hit@k and lists misses. Honest measure — no LLM, just retrieval.
With --rerank, retrieves top-n by embedding then reorders with a cross-encoder.
With --min-hit1/--min-hit3, exits non-zero when a threshold is missed (CI gate).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import config
import query


def evaluate(items, k: int, topn: int, reranker=None):
    hits1 = hitsk = 0
    misses = []
    per_query = []
    started = time.time()
    for item in items:
        q, expect = item["q"], item["expect"]
        top = query.retrieve(q, topn)
        if reranker is not None:
            top = reranker.rerank(q, top, k)
        else:
            top = top[:k]
        texts = " ".join(t for t, _, _ in top)
        h1 = bool(top) and expect in top[0][0]
        hk = expect in texts
        hits1 += h1
        hitsk += hk
        if not hk:
            misses.append((q, expect))
        per_query.append({"q": q, "expect": expect, "hit1": bool(h1), "hitk": bool(hk)})
    n = len(items)
    return {
        "n": n,
        "k": k,
        "topn": topn,
        "rerank": reranker is not None,
        "hit1": hits1 / n,
        "hitk": hitsk / n,
        "misses": misses,
        "per_query": per_query,
        "seconds": round(time.time() - started, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3, help="top-k for hit@k")
    ap.add_argument("--topn", type=int, default=10, help="candidate pool size when reranking")
    ap.add_argument("--rerank", action="store_true", help="add the cross-encoder rerank stage")
    ap.add_argument("--model", default=None, help="reranker HF id (default: rerank.MODEL)")
    ap.add_argument("--json", default=None, help="write the full result JSON here")
    ap.add_argument("--min-hit1", type=float, default=0.0, help="exit non-zero if hit@1 below this")
    ap.add_argument("--min-hit3", type=float, default=0.0, help="exit non-zero if hit@3 below this")
    args = ap.parse_args()

    items = json.loads(
        (Path(__file__).resolve().parent / "eval_questions.json").read_text(encoding="utf-8")
    )

    reranker = None
    if args.rerank:
        from rerank import Reranker

        reranker = Reranker(args.model) if args.model else Reranker()

    result = evaluate(items, args.k, args.topn, reranker)

    label = "embed+rerank" if args.rerank else "embed only"
    print(f"eval set: {result['n']} questions | top-{args.k} | {label} | pool {args.topn}")
    print(f"hit@1: {round(result['hit1'] * result['n'])}/{result['n']} = {result['hit1']:.0%}")
    print(f"hit@{args.k}: {round(result['hitk'] * result['n'])}/{result['n']} = {result['hitk']:.0%}")
    print(f"time: {result['seconds']}s")
    if result["misses"]:
        print("\nmisses:")
        for q, e in result["misses"]:
            print(f"  ✗ {q}  (expected: {e})")

    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nwrote {args.json}")

    failed = []
    if args.min_hit1 and result["hit1"] < args.min_hit1:
        failed.append(f"hit@1 {result['hit1']:.0%} < {args.min_hit1:.0%}")
    if args.min_hit3 and result["hitk"] < args.min_hit3:
        failed.append(f"hit@{args.k} {result['hitk']:.0%} < {args.min_hit3:.0%}")
    if failed:
        print("\n❌ EVAL GATE FAILED: " + "; ".join(failed))
        sys.exit(1)
    print("\n✅ eval gate passed")


if __name__ == "__main__":
    main()
