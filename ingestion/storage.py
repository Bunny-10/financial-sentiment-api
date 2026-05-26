"""SQLite-backed storage for quarterly filing sentiment records."""
import os
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

_db_path = os.getenv("DB_PATH", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "sentiments.db"))
os.makedirs(os.path.dirname(os.path.abspath(_db_path)), exist_ok=True)

engine = create_engine(f"sqlite:///{_db_path}", echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class FilingSentiment(Base):
    __tablename__ = "filing_sentiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String, index=True, nullable=False)
    period = Column(String, nullable=False)        # e.g. "2024Q1"
    form_type = Column(String, nullable=False)     # "10-Q" or "10-K"
    filed_date = Column(String, nullable=False)    # ISO date string
    bullish = Column(Float, nullable=False)
    bearish = Column(Float, nullable=False)
    neutral = Column(Float, nullable=False)
    label = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    chunks_analyzed = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(engine)


def upsert_sentiment(record: dict):
    session = SessionLocal()
    try:
        existing = (
            session.query(FilingSentiment)
            .filter_by(ticker=record["ticker"], period=record["period"])
            .first()
        )
        if existing:
            for k, v in record.items():
                setattr(existing, k, v)
        else:
            session.add(FilingSentiment(**record))
        session.commit()
    finally:
        session.close()


def get_company_sentiments(ticker: str) -> list[dict]:
    session = SessionLocal()
    try:
        rows = (
            session.query(FilingSentiment)
            .filter_by(ticker=ticker)
            .order_by(FilingSentiment.filed_date)
            .all()
        )
        return [
            {
                "period": r.period,
                "form_type": r.form_type,
                "filed_date": r.filed_date,
                "bullish": r.bullish,
                "bearish": r.bearish,
                "neutral": r.neutral,
                "label": r.label,
                "confidence": r.confidence,
                "chunks_analyzed": r.chunks_analyzed or 1,
            }
            for r in rows
        ]
    finally:
        session.close()
