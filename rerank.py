"""Cross-encoder reranking with NVIDIA Nemotron 3.5 Rerank (text-only path).

Optional stage: embed-retrieve a wider candidate set (top-N), then let a
cross-encoder reorder it down to top-k. The reranker is a 1.55B vision-language
cross-encoder; text-only documents skip the vision tower.

    from rerank import Reranker
    rr = Reranker()
    hits = rr.rerank("질문", hits, top_k=3)

Env:
    RERANK_MODEL  HF id (default nvidia/Nemotron-3.5-Rerank-1B-BF16)
"""
import os

import torch
from transformers import AutoModelForSequenceClassification, AutoProcessor

MODEL = os.environ.get("RERANK_MODEL", "nvidia/Nemotron-3.5-Rerank-1B-BF16")


class Reranker:
    def __init__(self, model_path: str = MODEL, device: str = None):
        self.device = device or ("cuda:0" if torch.cuda.is_available() else "cpu")
        default_dtype = self._pick_dtype()
        self.processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)
        self.model = self._load(model_path, default_dtype)

    def _pick_dtype(self):
        """bf16 needs Ampere+; T4 is Turing and silently produces NaN weights."""
        if not self.device.startswith("cuda"):
            return torch.float32
        if torch.cuda.is_bf16_supported():
            return torch.bfloat16
        return torch.float16

    def _load(self, model_path: str, dtype):
        """dtype= is the transformers>=4.56 spelling; torch_dtype= is the fallback."""
        base = {"trust_remote_code": True, "device_map": {"": self.device}}
        last = None
        for kwargs in (
            {"dtype": dtype, "attn_implementation": "sdpa"},
            {"torch_dtype": dtype, "attn_implementation": "sdpa"},
            {"dtype": dtype},
            {"torch_dtype": dtype},
        ):
            try:
                model = AutoModelForSequenceClassification.from_pretrained(model_path, **base, **kwargs)
                return model.eval()
            except (TypeError, ValueError) as exc:
                last = exc
                continue
        raise RuntimeError("could not load reranker: %s" % last)

    def score(self, query: str, documents):
        scores = []
        for text in documents:
            inputs = self.processor.apply_chat_template(
                [
                    {"role": "query", "content": [{"type": "text", "text": query}]},
                    {"role": "document", "content": [{"type": "text", "text": text}]},
                ],
                tokenize=True,
                add_generation_prompt=False,
                return_dict=True,
                return_tensors="pt",
            )
            inputs = {
                key: (value.to(self.device) if hasattr(value, "to") else value)
                for key, value in inputs.items()
            }
            with torch.inference_mode():
                scores.append(float(self.model(**inputs).logits.squeeze().float()))
        return scores

    def rerank(self, query: str, hits, top_k: int):
        """hits = [(text, meta, emb_score)] -> reranked [(text, meta, ce_score)]."""
        if not hits:
            return []
        scores = self.score(query, [text for text, _, _ in hits])
        order = sorted(range(len(hits)), key=lambda i: scores[i], reverse=True)
        return [(hits[i][0], hits[i][1], float(scores[i])) for i in order][:top_k]
