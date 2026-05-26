"""
SEC EDGAR async client.

Rate-limit: EDGAR allows 10 req/s; we use a 150 ms inter-request delay.
User-Agent header is required by EDGAR — set SEC_USER_AGENT in .env.
"""
import asyncio
import os
import re
from typing import Optional

import httpx
from bs4 import BeautifulSoup

_UA = os.getenv("SEC_USER_AGENT", "FinancialSentimentAPI research@fin-sentiment.io")
HEADERS = {"User-Agent": _UA, "Accept-Encoding": "gzip, deflate"}
EDGAR_BASE = "https://data.sec.gov"
SEC_BASE = "https://www.sec.gov"
RATE_DELAY = 0.15  # seconds between requests


async def _get(client: httpx.AsyncClient, url: str, **kwargs) -> httpx.Response:
    await asyncio.sleep(RATE_DELAY)
    return await client.get(url, timeout=30, **kwargs)


async def get_cik(ticker: str) -> Optional[str]:
    """Return zero-padded 10-digit CIK for a ticker, or None."""
    url = f"{SEC_BASE}/files/company_tickers.json"
    async with httpx.AsyncClient(headers=HEADERS) as client:
        resp = await _get(client, url)
        resp.raise_for_status()
        data = resp.json()
    for entry in data.values():
        if entry["ticker"].upper() == ticker.upper():
            return str(entry["cik_str"]).zfill(10)
    return None


async def get_filings(cik: str, form_types: list[str], limit: int = 10) -> list[dict]:
    """Return up to `limit` filings of given form types, newest first."""
    url = f"{EDGAR_BASE}/submissions/CIK{cik}.json"
    async with httpx.AsyncClient(headers=HEADERS) as client:
        resp = await _get(client, url)
        resp.raise_for_status()
        data = resp.json()

    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accessions = recent.get("accessionNumber", [])
    docs = recent.get("primaryDocument", [])
    periods = recent.get("reportDate", [])

    results = []
    for i, form in enumerate(forms):
        if form in form_types and len(results) < limit:
            results.append(
                {
                    "form_type": form,
                    "filed_date": dates[i] if i < len(dates) else "",
                    "accession": accessions[i] if i < len(accessions) else "",
                    "primary_doc": docs[i] if i < len(docs) else "",
                    "period": periods[i] if i < len(periods) else "",
                }
            )
    return results


async def fetch_filing_text(cik: str, accession: str, primary_doc: str) -> str:
    """Download a filing and return the relevant text (MD&A section preferred)."""
    accession_clean = accession.replace("-", "")
    url = f"{SEC_BASE}/Archives/edgar/data/{int(cik)}/{accession_clean}/{primary_doc}"

    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True) as client:
        try:
            resp = await _get(client, url)
            resp.raise_for_status()
            raw = resp.text
        except Exception as exc:
            print(f"[SEC] Failed to fetch {url}: {exc}")
            return ""

    if not raw.strip():
        return ""

    # Parse HTML filings
    if re.search(r"<html|<!doctype", raw[:200], re.IGNORECASE):
        soup = BeautifulSoup(raw, "lxml")
        mda = _extract_mda(soup)
        if mda and len(mda) > 500:
            return mda[:40_000]
        return soup.get_text(separator=" ", strip=True)[:40_000]

    # Plain-text filings
    return raw[:40_000]


# ---------------------------------------------------------------------------
# MD&A extraction helpers
# ---------------------------------------------------------------------------

_MDA_START = re.compile(
    r"(item\s+2[.\s]*management.{0,10}discussion|management.{0,10}discussion\s+and\s+analysis)",
    re.IGNORECASE,
)
_MDA_END = re.compile(
    r"item\s+3[.\s]|quantitative\s+and\s+qualitative\s+disclosures",
    re.IGNORECASE,
)


def _extract_mda(soup: BeautifulSoup) -> str:
    text = soup.get_text(separator="\n")
    m_start = _MDA_START.search(text)
    if not m_start:
        return ""
    start = m_start.start()
    tail = text[start + 100 :]
    m_end = _MDA_END.search(tail)
    end = (start + 100 + m_end.start()) if m_end else (start + 30_000)
    return text[start:end].strip()
