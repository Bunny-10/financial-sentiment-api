import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from api.models import CompanySentimentResponse, ScoreRequest, ScoreResponse
from api.sentiment import _load_pipeline, score_text
from ingestion.pipeline import ingest_company
from ingestion.storage import get_company_sentiments, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Fire model pre-load in a background thread so /health responds immediately.
    # The lru_cache ensures only one download ever runs; score_text blocks until ready.
    import asyncio

    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _load_pipeline)
    yield


app = FastAPI(
    title="Financial Sentiment API",
    version="1.0.0",
    description="FinBERT-powered scoring of financial text and SEC filings.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/score", response_model=ScoreResponse, summary="Score arbitrary financial text")
async def score(request: ScoreRequest):
    """Returns bullish/bearish/neutral scores + dominant label and confidence."""
    result = score_text(request.text)
    return ScoreResponse(**result)


@app.post(
    "/company/{ticker}/ingest",
    summary="Queue SEC filing ingestion for a ticker",
)
async def ingest(ticker: str, background_tasks: BackgroundTasks, quarters: int = 8):
    """
    Fetches the last `quarters` 10-Q/10-K filings from SEC EDGAR,
    scores each one with FinBERT, and stores results.
    Runs in the background — poll /company/{ticker}/sentiment to check results.
    """
    t = ticker.upper()
    background_tasks.add_task(ingest_company, t, quarters)
    return {"message": f"Ingestion queued for {t}", "quarters": quarters, "status": "queued"}


@app.get(
    "/company/{ticker}/sentiment",
    response_model=CompanySentimentResponse,
    summary="Get quarterly sentiment trajectory",
)
async def get_sentiment(ticker: str):
    """Returns all stored quarterly sentiment records for the ticker."""
    t = ticker.upper()
    records = get_company_sentiments(t)
    if not records:
        raise HTTPException(
            status_code=404,
            detail=f"No data for {t}. POST /company/{t}/ingest to fetch SEC filings.",
        )
    return CompanySentimentResponse(ticker=t, quarters=len(records), data=records)
