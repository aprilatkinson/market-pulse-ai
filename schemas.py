"""Pydantic schemas for validated, portfolio-ready outputs."""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, conint

SentimentLabel = Literal["positive", "negative", "neutral", "mixed"]
RiskDomain = Literal[
    "regulatory",
    "brand_safety",
    "misleading_claims",
    "platform_dependency",
    "market_volatility",
    "privacy_security",
]


class MarketingBrief(BaseModel):
    headline: str = Field(..., min_length=5)
    what_happened: List[str] = Field(..., min_length=1, max_length=5)
    why_it_matters_for_marketers: List[str] = Field(..., min_length=1, max_length=5)
    audiences_impacted: List[str] = Field(default_factory=list, max_length=10)
    channel_angles: List[str] = Field(default_factory=list, max_length=6)

    sentiment: SentimentLabel
    confidence: conint(ge=0, le=100)

    risk_flags: List[str] = Field(default_factory=list, max_length=10)
    risk_score: conint(ge=0, le=100)
    risk_domains: List[RiskDomain] = Field(default_factory=list, max_length=10)
    actionability_score: conint(ge=1, le=5)

    recommended_actions: List[str] = Field(..., min_length=1, max_length=5)

class ProcessedArticle(BaseModel):
    title: str
    source: str
    url: str
    published_at: str
    signals: dict
    executive_recommendation: str | None = None

    provider_summary: str
    provider_analysis: str

    tags: List[str] = Field(default_factory=list, max_length=10)
    signals: dict
    brief: MarketingBrief
