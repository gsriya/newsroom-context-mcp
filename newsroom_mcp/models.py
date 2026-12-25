from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Article(BaseModel):
    id: str
    story_id: int
    version: int
    date: date
    source: str
    headline: str
    body: str


class Chunk(BaseModel):
    article_id: str
    date: date
    source: str
    text: str
    score: float = 0.0


class ContextPack(BaseModel):
    query: str
    strategy: str
    budget_tokens: int
    used_tokens: int
    chunks: list[Chunk]
    dropped_duplicates: int = 0

    def render(self) -> str:
        """What an agent actually receives: newest first, each chunk labelled with date and source."""
        return "\n\n".join(f"[{c.date.isoformat()} | {c.source} | {c.article_id}] {c.text}" for c in self.chunks)


class Claim(BaseModel):
    kind: Literal["number", "date", "quote"]
    text: str
    speaker: str | None = None


class ClaimResult(BaseModel):
    claim: Claim
    status: Literal["supported", "unsupported", "misattributed"]
    evidence: str | None = Field(default=None, description="article id that supports the claim")
    note: str = ""
