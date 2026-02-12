"""Signal extraction layer: objective facts before marketing interpretation."""
from typing import List, Literal
from pydantic import BaseModel, Field, conint


SignalType = Literal[
    "platform_change",
    "product_launch",
    "regulation_policy",
    "pricing_monetization",
    "security_privacy",
    "earnings_financial",
    "partnership_mna",
    "creator_media_trend",
    "other",
]

class Signal(BaseModel):
    signal_type: SignalType
    summary_facts: List[str] = Field(..., min_length=1, max_length=6)
    impacted_markets: List[str] = Field(default_factory=list, max_length=8)
    urgency: conint(ge=1, le=5)  # 1 low, 5 immediate
    confidence: conint(ge=0, le=100)

class SignalPacket(BaseModel):
    signals: List[Signal] = Field(default_factory=list, max_length=5)
