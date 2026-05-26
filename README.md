---
title: Financial Sentiment Engine
emoji: 📈
colorFrom: green
colorTo: red
sdk: docker
app_port: 7860
pinned: false
---

# Financial Sentiment Engine

FinBERT-powered sentiment analysis over SEC 10-Q/10-K filings — 8-quarter trajectory chart, real-time text scorer, and a RAG integration hook.

## Architecture

```
POST /score              →  FinBERT (ProsusAI/finbert) → bullish / bearish / neutral + confidence
POST /company/{t}/ingest →  SEC EDGAR → MD&A extraction → FinBERT → SQLite
GET  /company/{t}/sentiment → stored quarterly records
Streamlit UI             →  trajectory chart + inline scorer (port 7860)
rag/hook.py              →  SentimentRAGHook — annotates RAG documents with sentiment tags
```

## Quick start (local)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

./run_api.sh      # FastAPI on :8000  (downloads ~500 MB FinBERT model on first run)
./run_ui.sh       # Streamlit on :8501
```

## API

```bash
# Score any text
curl -X POST http://localhost:8000/score \
  -H "Content-Type: application/json" \
  -d '{"text": "Revenue surged 22% driven by strong cloud growth."}'

# Ingest the last 8 SEC filings for a ticker (background job)
curl -X POST "http://localhost:8000/company/AAPL/ingest?quarters=8"

# Fetch stored quarterly trajectory
curl http://localhost:8000/company/AAPL/sentiment
```

## RAG hook

```python
from rag.hook import SentimentRAGHook

hook = SentimentRAGHook()                        # default: localhost:8000
enriched = hook(retrieved_chunks)               # prepends [SENTIMENT: BULLISH 87%] to each doc
block   = hook.sentiment_context_block("AAPL")  # compact prompt-injection summary
```

## Project layout

| Path | Purpose |
|---|---|
| `api/sentiment.py` | FinBERT engine — chunks long texts into 400-token windows, averages scores |
| `api/main.py` | FastAPI app — `/score`, `/company/{t}/ingest`, `/company/{t}/sentiment` |
| `ingestion/sec_client.py` | Async SEC EDGAR client — CIK lookup, filing fetch, MD&A extraction |
| `ingestion/pipeline.py` | Multi-quarter ingestion orchestrator |
| `ingestion/storage.py` | SQLAlchemy + SQLite storage |
| `ui/app.py` | Streamlit dashboard — trajectory chart + inline text scorer |
| `rag/hook.py` | `SentimentRAGHook` — drop-in for LangChain or custom RAG pipelines |

## Notes

- FinBERT labels map as: `positive → bullish`, `negative → bearish`, `neutral → neutral`
- SEC EDGAR filings are written in legal language; full-filing scores lean neutral (~80%). For sharper signals, score earnings call transcripts or analyst reports via `/score`.
- SQLite DB is ephemeral on HF Spaces (resets on container restart). Run locally for persistence.
