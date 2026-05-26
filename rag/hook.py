"""
RAG Assistant Integration Hook.

Drop-in helper that annotates retrieved documents with FinBERT sentiment
before they are fed into the LLM context window.

Usage
-----
    from rag.hook import SentimentRAGHook

    hook = SentimentRAGHook()

    # Annotate a list of retrieved passages
    enriched_docs = hook(retrieved_chunks)

    # Score a single string
    scores = hook.score("Revenue rose 12% this quarter.")

    # Fetch pre-computed company trajectory
    trajectory = hook.company_trajectory("AAPL")
"""
import os
from typing import Optional

import httpx

_API_BASE = os.getenv("API_BASE", "http://localhost:8000")


# ── Low-level helpers ───────────────────────────────────────────────────────────

def score_text(text: str, api_base: str = _API_BASE) -> dict:
    """POST /score — returns bullish/bearish/neutral + label + confidence."""
    with httpx.Client(timeout=60) as client:
        resp = client.post(f"{api_base}/score", json={"text": text})
        resp.raise_for_status()
        return resp.json()


def get_company_trajectory(ticker: str, api_base: str = _API_BASE) -> Optional[dict]:
    """GET /company/{ticker}/sentiment — returns None if no data exists yet."""
    with httpx.Client(timeout=10) as client:
        resp = client.get(f"{api_base}/company/{ticker}/sentiment")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()


def enrich_document(text: str, api_base: str = _API_BASE) -> str:
    """
    Prepend a sentiment annotation tag to a document string.

    Example output:
        [SENTIMENT: BULLISH 87%] Revenue rose 18% this quarter…
    """
    try:
        s = score_text(text, api_base)
        tag = f"[SENTIMENT: {s['label'].upper()} {s['confidence']:.0%}]"
        return f"{tag} {text}"
    except Exception:
        return text


# ── High-level hook class ───────────────────────────────────────────────────────

class SentimentRAGHook:
    """
    Callable hook for RAG pipelines.

    Pass an instance as a post-retrieval transformer:
        docs = retriever.get_relevant_documents(query)
        docs = sentiment_hook(docs)   # annotates in place

    Accepts either plain strings or LangChain-style Document objects
    (anything with a `.page_content` attribute).
    """

    def __init__(self, api_base: str = _API_BASE):
        self.api_base = api_base

    # Called when the hook is used as `hook(documents)`
    def __call__(self, documents: list) -> list:
        enriched = []
        for doc in documents:
            if isinstance(doc, str):
                enriched.append(enrich_document(doc, self.api_base))
            elif hasattr(doc, "page_content"):
                doc.page_content = enrich_document(doc.page_content, self.api_base)
                enriched.append(doc)
            else:
                enriched.append(doc)
        return enriched

    def score(self, text: str) -> dict:
        """Score a single text snippet."""
        return score_text(text, self.api_base)

    def company_trajectory(self, ticker: str) -> Optional[dict]:
        """Return stored quarterly sentiment for a ticker."""
        return get_company_trajectory(ticker, self.api_base)

    def sentiment_context_block(self, ticker: str) -> str:
        """
        Build a compact context string for injecting company sentiment history
        into a RAG prompt.

        Example output:
            ## AAPL Sentiment History
            2024Q2 (10-Q): BULLISH 84%
            2024Q1 (10-Q): NEUTRAL 61%
            …
        """
        trajectory = self.company_trajectory(ticker)
        if not trajectory or not trajectory.get("data"):
            return f"No sentiment history found for {ticker}."

        lines = [f"## {ticker} Sentiment History"]
        for rec in reversed(trajectory["data"]):
            lines.append(
                f"  {rec['period']} ({rec['form_type']}): "
                f"{rec['label'].upper()} {rec['confidence']:.0%}"
            )
        return "\n".join(lines)
