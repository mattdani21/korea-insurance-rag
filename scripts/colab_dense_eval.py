"""Second Colab job: dense-index stress test for the reranker.

Short windows (~160 chars) make retrieval hard and the candidate pool large, so
hit@1 has headroom and the rerank delta is measurable instead of saturated.

    python scripts/colab_dense_eval.py --repo /content/repo --out /content/results_dense.jsonl
"""
import argparse
import json
import os
import subprocess
import sys
import time

PY = sys.executable


def journal(path, step, status, **extra):
    line = {"step": step, "status": status, "ts": int(time.time()), **extra}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(line) + "\n")
    print(json.dumps(line), flush=True)


def run(cmd, cwd, env):
    print("+ " + " ".join(cmd), flush=True)
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout[-3000:], flush=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], flush=True)
        raise SystemExit("failed: %s" % " ".join(cmd))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="/content/repo")
    ap.add_argument("--out", default="/content/results_dense.jsonl")
    ap.add_argument("--index", default="/content/index_dense")
    ap.add_argument("--size", type=int, default=160)
    ap.add_argument("--overlap", type=int, default=40)
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args()

    env = dict(os.environ, INDEX_DIR=args.index, PYTHONPATH=args.repo)
    journal(args.out, "dense_index", "start", size=args.size)
    run([PY, "scripts/dense_index.py", "--size", str(args.size), "--overlap", str(args.overlap)], args.repo, env)
    journal(args.out, "dense_index", "ok")

    for arm in ("embed", "rerank"):
        path = "/content/eval-dense-%s.json" % arm
        cmd = [PY, "eval.py", "--k", str(args.k), "--topn", str(args.topn), "--json", path]
        if arm == "rerank":
            cmd.append("--rerank")
        journal(args.out, "eval", "start", arm=arm)
        run(cmd, args.repo, env)
        result = json.load(open(path))
        journal(
            args.out,
            "eval",
            "ok",
            arm=arm,
            hit1=result["hit1"],
            hitk=result["hitk"],
            misses=len(result["misses"]),
            seconds=result["seconds"],
        )
    journal(args.out, "job", "ok")


if __name__ == "__main__":
    main()
