# When the right clause is missing

A policyholder asks **“보험증권은 언제 받을 수 있나요?”** (When will I receive my policy document?). The [sample contract](../data/sample_contract_ko.md) covers delivery in 제2조. In the [baseline run](rerank-eval/committed-7chunks-embed.json), the first three passages all missed that identifier. Asking a model to cite its sources would not fix the missing passage.

## Isolate the retrieval error

I kept the question set and source documents fixed and varied two things: passage length and whether a second model reordered the candidates. The experiment scored retrieval before generating any prose.

The default index has seven passages. A ten-passage shortlist therefore contains the entire corpus. The reranker put the expected clause first on all 20 questions, including the delivery question. This is a useful check of ordering, but it tells us very little about finding a clause in a large collection.

With **19 shorter passages**, the same shortlist could leave relevant text out. The expected clause appeared first on 12 questions using embeddings and 14 after reranking. Both methods found it in the top three on all 20 questions.

## What I would ship next

For this small corpus, I would keep the simpler retrieval path and show the reader multiple excerpts. With the shorter passages, the larger model improved the first result on two questions but gave a reader looking at three results no additional hits. A workflow that uses only the first passage could make a different trade-off.

Before applying this to real policies, I would test separately on authorised documents with repeated clause numbers across policy versions. The [current scorer](../eval.py) checks for a string in a passage. It cannot distinguish the right clause in the wrong policy, or tell whether the passage is sufficient to answer the question.

## Reproduce the comparison

See the [four runs and commands](RERANK-EVAL.md) and the [question set](../eval_questions.json). The [CI workflow](../.github/workflows/test.yml) checks the default embedding path against the sample corpus; it does not run the GPU reranker or grade generated answers.
