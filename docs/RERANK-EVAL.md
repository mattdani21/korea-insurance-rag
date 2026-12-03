# Reranker A/B — Nemotron-3.5-Rerank-1B on the Korean insurance corpus

**Run:** 2026-12-03 · Colab L4 (23 GB) · torch 2.14.1+cu130 · transformers 5.24.0 · bf16
**Model:** `nvidia/Nemotron-3.5-Rerank-1B-BF16` (1.55B vision-language cross-encoder, text-only path)
**Question set:** the repo's 20 Korean questions, unchanged.

The only variable is the reordering stage:

- **embed only** — cosine top-3 of the index.
- **embed + rerank** — cosine top-10, cross-encoder scores each (query, passage) pair, keep top-3.

Two index shapes, because the committed one saturates:

| index | arm | hit@1 | hit@3 |
|---|---|---|---|
| committed, 7 chunks (~450 chars) | embed only | 16/20 = 80% | 19/20 = 95% |
| committed, 7 chunks | **+ rerank 1B** | **20/20 = 100%** | **20/20 = 100%** |
| dense, 19 windows (~160 chars, 40 overlap) | embed only | 12/20 = 60% | 20/20 = 100% |
| dense, 19 windows | **+ rerank 1B** | **14/20 = 70%** | **20/20 = 100%** |

Per-question flips at hit@1 (no regressions in either arm):

- committed: 제2조, 제4조, 제6조, 제7조 moved to rank 1.
- dense: 제4조, 제5조 moved to rank 1.

Raw results: `docs/rerank-eval/*.json` (per-query hit flags included).

## Reading it honestly

- **A reranker reorders; it cannot add recall.** In the dense arm hit@3 was
  already 100%, so +10 points there means "the right clause reached rank 1",
  not "we found something new". If the candidate pool misses a passage, no
  cross-encoder saves it.
- **n = 20, so one question is 5 points.** +20 and +10 are four and two
  questions. Directionally consistent across both index shapes, but not
  statistically meaningful on its own.
- **The committed 100% is saturation, not a production promise.** Seven
  candidates for twenty questions means the reranker sees the entire corpus.
  The dense run is the more honest read of the effect.
- **Cost is real.** 1.55B params, a 3.1 GB bf16 checkpoint, and torch +
  transformers in a stack that was ONNX-only. On the L4 the scoring pass for
  200 pairs took ~2 s; the ~40 s arm time is dominated by query embedding.
- The tweet's second claim ("cuts token usage") is downstream of this
  measurement: better ordering lets a smaller top-k reach context. This run
  measures the ordering half only.

## Reproduce

```bash
# Colab L4 (or any CUDA GPU)
pip install fastembed pypdf
python -c "from rerank import Reranker; print(Reranker().score('보험금 지급 사유', ['보험금은 약관에 정한 사유로 지급한다.','날씨가 맑다.']))"

# committed index
python eval.py --k 3 --topn 10 --json /tmp/embed.json
python eval.py --k 3 --topn 10 --rerank --json /tmp/rerank.json

# dense index (harder retrieval, more candidates)
INDEX_DIR=/tmp/index_dense python scripts/dense_index.py --size 160 --overlap 40
INDEX_DIR=/tmp/index_dense python eval.py --k 3 --topn 10 --json /tmp/d-embed.json
INDEX_DIR=/tmp/index_dense python eval.py --k 3 --topn 10 --rerank --json /tmp/d-rerank.json
```

Drivers used for this run: `scripts/colab_rerank_eval.py` (committed index) and
`scripts/colab_dense_eval.py` (dense index), both journaled one JSON line per
step so a restart is cheap.
