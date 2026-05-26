from pydantic import BaseModel, Field
from typing import List


class ScoreRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Financial text to score")


class ScoreResponse(BaseModel):
    bullish: float
    bearish: float
    neutral: float
    label: str
    confidence: float
    chunks_analyzed: int = 1


class QuarterlySentiment(BaseModel):
    period: str
    form_type: str
    filed_date: str
    bullish: float
    bearish: float
    neutral: float
    label: str
    confidence: float
    chunks_analyzed: int


class CompanySentimentResponse(BaseModel):
    ticker: str
    quarters: int
    data: List[QuarterlySentiment]
