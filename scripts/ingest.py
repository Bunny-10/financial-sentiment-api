#!/usr/bin/env python
"""
CLI ingestion tool — run without starting the API server.

Usage:
    python -m scripts.ingest AAPL
    python -m scripts.ingest MSFT --quarters 4
    python -m scripts.ingest AAPL MSFT TSLA NVDA     # batch
"""
import argparse
import asyncio
import sys
from pathlib import Path

# Ensure project root is on sys.path when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ingestion.pipeline import ingest_company


async def _run(tickers: list[str], quarters: int) -> None:
    for ticker in tickers:
        await ingest_company(ticker.upper(), quarters)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest SEC filings and score with FinBERT")
    parser.add_argument("tickers", nargs="+", help="One or more ticker symbols, e.g. AAPL MSFT")
    parser.add_argument("--quarters", type=int, default=8, help="Number of quarters to fetch (default: 8)")
    args = parser.parse_args()

    asyncio.run(_run(args.tickers, args.quarters))


if __name__ == "__main__":
    main()
