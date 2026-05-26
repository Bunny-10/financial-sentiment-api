"""
FinBERT-based sentiment scoring engine.

ProsusAI/finbert labels: positive → bullish, negative → bearish, neutral → neutral.
Long texts are split into ~400-token chunks and scores are averaged across chunks.
"""
import os
from functools import lru_cache
from typing import List

import torch
from transformers import pipeline as hf_pipeline

MODEL_NAME = "ProsusAI/finbert"
CHUNK_TOKENS = 400  # safely under 512-token limit with [CLS]/[SEP] overhead


@lru_cache(maxsize=1)
def _load_pipeline():
    device_env = os.getenv("FINBERT_DEVICE", "cpu")
    device = 0 if (device_env == "cuda" and torch.cuda.is_available()) else -1
    return hf_pipeline(
        "text-classification",
        model=MODEL_NAME,
        tokenizer=MODEL_NAME,
        top_k=None,
        device=device,
    )


def _score_single(pipe, text: str) -> dict:
    """Score one text chunk. Returns {positive, negative, neutral} float dict."""
    result = pipe(text, truncation=True, max_length=512)
    # transformers ≥5.x wraps single-string output in an extra list:
    #   [[{"label": "positive", "score": 0.9}, ...]]
    # transformers 4.x returns a flat list:
    #   [{"label": "positive", "score": 0.9}, ...]
    items = result[0] if isinstance(result[0], list) else result
    return {item["label"]: item["score"] for item in items}


def score_text(text: str) -> dict:
    """
    Score arbitrary-length financial text with FinBERT.
    Chunks texts longer than CHUNK_TOKENS and averages scores.
    """
    pipe = _load_pipeline()
    tokenizer = pipe.tokenizer

    token_ids = tokenizer.encode(text, add_special_tokens=False)

    if len(token_ids) <= CHUNK_TOKENS:
        chunks = [text]
    else:
        chunks: List[str] = []
        for i in range(0, len(token_ids), CHUNK_TOKENS):
            chunk_ids = token_ids[i : i + CHUNK_TOKENS]
            chunk_text = tokenizer.decode(chunk_ids, skip_special_tokens=True)
            if chunk_text.strip():
                chunks.append(chunk_text)

    if not chunks:
        return {
            "bullish": 0.333,
            "bearish": 0.333,
            "neutral": 0.334,
            "label": "neutral",
            "confidence": 0.334,
            "chunks_analyzed": 0,
        }

    raw_scores: List[dict] = []
    for chunk in chunks:
        try:
            raw_scores.append(_score_single(pipe, chunk))
        except Exception:
            continue

    if not raw_scores:
        return {
            "bullish": 0.333,
            "bearish": 0.333,
            "neutral": 0.334,
            "label": "neutral",
            "confidence": 0.334,
            "chunks_analyzed": 0,
        }

    n = len(raw_scores)
    bullish = sum(s.get("positive", 0.0) for s in raw_scores) / n
    bearish = sum(s.get("negative", 0.0) for s in raw_scores) / n
    neutral = sum(s.get("neutral", 0.0) for s in raw_scores) / n

    scores = {"bullish": bullish, "bearish": bearish, "neutral": neutral}
    label = max(scores, key=scores.get)

    return {
        "bullish": round(bullish, 4),
        "bearish": round(bearish, 4),
        "neutral": round(neutral, 4),
        "label": label,
        "confidence": round(scores[label], 4),
        "chunks_analyzed": n,
    }
