"""
Multi-quarter SEC filing ingestion pipeline.

Fetches up to `quarters` 10-Q and 10-K filings for a ticker,
scores each with FinBERT, and stores results in SQLite.
"""
import asyncio
from datetime import datetime

from api.sentiment import score_text
from ingestion.sec_client import fetch_filing_text, get_cik, get_filings
from ingestion.storage import init_db, upsert_sentiment


def _period_label(filed_date: str, report_date: str) -> str:
    """Convert a report/filed date to a period label like '2024Q1'."""
    date_str = (report_date or filed_date or "")[:10]
    if not date_str:
        return "Unknown"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        quarter = (dt.month - 1) // 3 + 1
        return f"{dt.year}Q{quarter}"
    except ValueError:
        return date_str[:7]


async def ingest_company(ticker: str, quarters: int = 8) -> None:
    """
    Main ingestion entry point.  Safe to call from FastAPI BackgroundTasks
    (already async) or via asyncio.run() from the CLI.
    """
    init_db()
    print(f"[Ingest] {ticker}: starting (up to {quarters} quarters)")

    cik = await get_cik(ticker)
    if not cik:
        print(f"[Ingest] {ticker}: CIK not found — is this a valid S&P 500 ticker?")
        return
    print(f"[Ingest] {ticker}: CIK={cik}")

    filings = await get_filings(cik, form_types=["10-Q", "10-K"], limit=quarters)
    if not filings:
        print(f"[Ingest] {ticker}: no 10-Q/10-K filings found")
        return
    print(f"[Ingest] {ticker}: {len(filings)} filings to process")

    for filing in filings:
        period = _period_label(filing["filed_date"], filing["period"])
        tag = f"{ticker} {filing['form_type']} {period}"
        print(f"[Ingest] Processing {tag}")

        text = await fetch_filing_text(cik, filing["accession"], filing["primary_doc"])
        if not text or len(text) < 100:
            print(f"[Ingest] {tag}: skipping — empty or too short")
            continue

        scores = score_text(text)

        upsert_sentiment(
            {
                "ticker": ticker,
                "period": period,
                "form_type": filing["form_type"],
                "filed_date": filing["filed_date"],
                "bullish": scores["bullish"],
                "bearish": scores["bearish"],
                "neutral": scores["neutral"],
                "label": scores["label"],
                "confidence": scores["confidence"],
                "chunks_analyzed": scores.get("chunks_analyzed", 1),
            }
        )
        print(
            f"[Ingest] {tag}: {scores['label']} "
            f"(B={scores['bullish']:.2%} N={scores['neutral']:.2%} Be={scores['bearish']:.2%}, "
            f"{scores['chunks_analyzed']} chunks)"
        )

    print(f"[Ingest] {ticker}: complete")
