# Korean insurance clause search · 보험약관 검색

“보험증권은 언제 받을 수 있나요?” asks when the policyholder will receive their policy document. The answer is in [제2조 of the sample contract](data/sample_contract_ko.md). In the first retrieval test, that clause **didn’t appear in the top three results**.

This project separates finding the clause from writing an answer. You can inspect the retrieved passages, compare ranking methods and run the evaluation without an LLM.

[Case study](docs/CASE_STUDY.md) · [Reranking experiment](docs/RERANK-EVAL.md) · [Per-question results](docs/rerank-eval) · [Test workflow](.github/workflows/test.yml)

## Try retrieval locally

Use Python 3.11 from the repository root. The first run downloads the embedding model. No generation service or API key is required for these commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ingest.py
python query.py "보험증권은 언제 받을 수 있나요?" --no-llm --k 3
python query.py "보험금 지급 사유는 무엇인가요?" --no-llm --doc claims
python eval.py --min-hit1 0.8 --min-hit3 0.95
```

`--doc` filters by a substring of the source filename. To inspect the results in a browser, run `uvicorn app:app --reload` and open `http://127.0.0.1:8000`. The API exposes `GET /documents` and `POST /ask`.

## What changed with reranking?

The [20 questions](eval_questions.json) target clauses in a synthetic contract and claims guide. A hit means the expected clause identifier appears in the retrieved text. It does **not** mean an answer is correct.

| Index | First result, embeddings | First result, reranked | Top three, embeddings → reranked |
| --- | ---: | ---: | ---: |
| 7 passages | 16/20 | 20/20 | 19/20 → 20/20 |
| 19 shorter passages | 12/20 | 14/20 | 20/20 → 20/20 |

On the smaller index the reranker sees every passage. The second experiment makes it choose from a shortlist of ten. There it moved the right clause into first place for two more questions, without improving top-three coverage. See the [experiment notes](docs/RERANK-EVAL.md) for the model, cost and limitations.

## How it works

1. [`ingest.py`](ingest.py) splits Markdown, text or PDF files into overlapping passages. FastEmbed runs `intfloat/multilingual-e5-large` locally and writes vectors and metadata to `index/`.
2. [`query.py`](query.py) scores passages by cosine similarity in NumPy. The CLI and web app use this path. [`eval.py`](eval.py) can also apply an optional [cross-encoder](rerank.py) to the candidate list.
3. If generation is configured, the model receives the question and retrieved passages. The UI displays source excerpts separately so the reader can check them.

## Data and deployment

The [sample documents](data) are fictional. They are not official policy terms or a basis for a coverage decision. **Do not use customer records or confidential policies in this demo.**

The CLI’s `--no-llm` option keeps generation off. The web app uses a provider when `DEEPSEEK_API_KEY` is set in the process environment. The default endpoint is DeepSeek; `LLM_BASE_URL` and `LLM_MODEL` override the endpoint and model. Keep credentials outside the repository. See [`config.py`](config.py) for the settings.

The [Dockerfile](Dockerfile) builds the index during the image build and serves the app on `PORT` (default `8000`). Any files in the build context may end up in the image. Use only the sample corpus.
