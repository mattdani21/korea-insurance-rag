# Reranker A/B — Nemotron-3.5-Rerank-1B on the Korean insurance corpus

**Run:** 2026-12-03 · Colab L4 (23 GB) · torch 2.14.1+cu130 · transformers 5.24.0 · bf16
**Model:** `nvidia/Nemotron-3.5-Rerank-1B-BF16` (1.55B vision-language cross-encoder, text-only path)
**Question set:** the repo's 20 Korean questions, unchanged.

Within each index, the only variable is the reordering stage:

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

[Raw results](rerank-eval) include hit flags for each question.

## Interpreting the result

- **Reranking can change the top three, but cannot recover a passage missing from the shortlist.** In the dense arm hit@3 was
  already 100%, so +10 points there means "the right clause reached rank 1",
  not "we found something new". If the candidate pool misses a passage, no
  cross-encoder saves it.
- **n = 20, so one question is 5 points.** +20 and +10 are four and two
  questions. Directionally consistent across both index shapes, but not
  statistically meaningful on its own.
- **The committed 100% is saturation, not a production promise.** Seven
  candidates for twenty questions means the reranker sees the entire corpus.
  The dense run is the more honest read of the effect.
- **Compute cost.** 1.55B params, a 3.1 GB bf16 checkpoint, and torch +
  transformers in a stack that was ONNX-only. On the L4 the scoring pass for
  200 pairs took ~2 s; the ~40 s arm time is dominated by query embedding.
- The experiment measured ordering. It did not measure answer quality or downstream token use.

## Reproduce

Use a separate environment with the dependencies in [`requirements.txt`](../requirements.txt), PyTorch and Transformers. The recorded runs used the versions above. The optional reranker loads external model code; review it and use a disposable environment without credentials. Run these commands from the repository root.

```sh
# Default index
python ingest.py
python eval.py --k 3 --topn 10
python eval.py --k 3 --topn 10 --rerank

# Shorter passages in a separate index
INDEX_DIR=index/dense python -m scripts.dense_index --size 160 --overlap 40
INDEX_DIR=index/dense python eval.py --k 3 --topn 10
INDEX_DIR=index/dense python eval.py --k 3 --topn 10 --rerank
```

The original Colab drivers are [the default-index run](../scripts/colab_rerank_eval.py) and [the dense-index run](../scripts/colab_dense_eval.py). The labels “committed” and “dense” in the results refer to the index configurations, not a requirement to commit local index files.
