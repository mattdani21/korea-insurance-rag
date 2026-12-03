"""Colab driver: Nemotron-3.5 reranker A/B on korea-insurance-rag.

Runs two corpus shapes (the committed 450-char index and a denser 200-char
index), each with embed-only and embed+rerank arms, and journals one JSON line
per step so a restart is cheap.

    python colab_rerank_eval.py --repo /content/repo --out /content/results.jsonl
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


def run(cmd, cwd, env=None, check=True):
    print("+ " + " ".join(cmd), flush=True)
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout[-4000:], flush=True)
    if result.returncode != 0:
        print(result.stderr[-4000:], flush=True)
        if check:
            raise SystemExit("command failed: %s" % " ".join(cmd))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="/content/repo")
    ap.add_argument("--out", default="/content/results.jsonl")
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--chunk-sizes", default="450,200")
    args = ap.parse_args()

    repo = args.repo
    out = args.out

    # 1. Install the retrieval deps (torch/transformers ship with Colab).
    journal(out, "install", "start")
    run([PY, "-m", "pip", "install", "-q", "fastembed", "pypdf"], cwd=repo)
    journal(out, "install", "ok")

    # 2. Probe the runtime: versions + GPU.
    probe = run(
        [PY, "-c", "import torch,transformers;print(torch.__version__, transformers.__version__, torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu')"],
        cwd=repo,
    )
    journal(out, "probe", "ok", detail=probe.stdout.strip().splitlines()[-1] if probe.stdout else "")

    # 3. Reranker smoke: two obviously-ordered pairs must score in order.
    journal(out, "smoke", "start")
    smoke = run(
        [PY, "-c", "from rerank import Reranker;r=Reranker();s=r.score('보험금 지급 사유', ['보험금은 약관에 정한 사유로 지급한다.','날씨가 맑다.']);print(s)"],
        cwd=repo,
    )
    scores = json.loads(smoke.stdout.strip().splitlines()[-1])
    if scores[0] <= scores[1]:
        journal(out, "smoke", "FAIL", scores=scores)
        raise SystemExit("reranker smoke failed: relevant doc did not outrank")
    journal(out, "smoke", "ok", scores=scores)

    # 4. One arm per chunk size: ingest, embed-only, embed+rerank.
    for chunk_size in [c.strip() for c in args.chunk_sizes.split(",") if c.strip()]:
        env = dict(os.environ, CHUNK_SIZE=chunk_size)
        tag = "cs" + chunk_size
        journal(out, "ingest", "start", tag=tag)
        run([PY, "ingest.py"], cwd=repo, env=env)
        journal(out, "ingest", "ok", tag=tag)

        for arm in ("embed", "rerank"):
            result_path = os.path.join("/content", "eval-%s-%s.json" % (tag, arm))
            cmd = [PY, "eval.py", "--k", str(args.k), "--topn", str(args.topn), "--json", result_path]
            if arm == "rerank":
                cmd.append("--rerank")
            journal(out, "eval", "start", tag=tag, arm=arm)
            run(cmd, cwd=repo, env=env)
            result = json.load(open(result_path))
            journal(
                out,
                "eval",
                "ok",
                tag=tag,
                arm=arm,
                hit1=result["hit1"],
                hitk=result["hitk"],
                seconds=result["seconds"],
                misses=len(result["misses"]),
            )

    journal(out, "job", "ok", out=out)


if __name__ == "__main__":
    main()
