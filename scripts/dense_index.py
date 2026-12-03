"""Build a deliberately dense index (small windows) to stress-test retrieval.

The committed index packs ~450-char chunks and only yields a handful of
candidates, which saturates hit@1 and hides any reranker effect. This splits the
same documents into short sentence windows so the candidate pool is large enough
for a reranker to matter.

    INDEX_DIR=/tmp/index_dense python scripts/dense_index.py --size 160 --overlap 40
    INDEX_DIR=/tmp/index_dense python eval.py --k 3 --topn 10 [--rerank]
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np

import config
from ingest import read_docs


def windows(text: str, size: int, overlap: int):
    parts = re.split(r"(?<=[.!?。？！])\s+|\n\s*\n", text)
    chunks, buf = [], ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        while len(part) > size:
            chunks.append(part[:size])
            part = part[size - overlap :]
        if len(buf) + len(part) + 1 <= size:
            buf = (buf + " " + part).strip()
        else:
            if buf:
                chunks.append(buf)
            buf = part
    if buf:
        chunks.append(buf)
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=160)
    ap.add_argument("--overlap", type=int, default=40)
    ap.add_argument("--out", default=None, help="index dir (defaults to config.INDEX_DIR)")
    args = ap.parse_args()

    docs = read_docs(config.DATA_DIR)
    chunks, meta = [], []
    for name, text in docs:
        for i, piece in enumerate(windows(text, args.size, args.overlap)):
            chunks.append(piece)
            meta.append({"doc": name, "chunk": i})
    print(f"docs: {len(docs)} | windows: {len(chunks)} (size {args.size}, overlap {args.overlap})")

    from fastembed import TextEmbedding

    model = TextEmbedding(model_name=config.EMBED_MODEL)
    vectors = np.array(list(model.embed(["passage: " + c for c in chunks])), dtype="float32")

    out = Path(args.out) if args.out else config.INDEX_DIR
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "vectors.npz", vectors=vectors)
    (out / "chunks.json").write_text(
        json.dumps({"chunks": chunks, "meta": meta}, ensure_ascii=False), encoding="utf-8"
    )
    print(f"index saved: {vectors.shape[0]} vectors x {vectors.shape[1]} dims -> {out}")


if __name__ == "__main__":
    main()
