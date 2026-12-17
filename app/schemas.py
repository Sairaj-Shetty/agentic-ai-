from datetime import UTC, date, datetime
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field, HttpUrl, StringConstraints


def utcnow():
    return datetime.now(UTC)


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ResearchRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True)] = Field(
        min_length=10, max_length=2000
    )


class Plan(BaseModel):
    objective: str = Field(max_length=2000)
    subtasks: list[ShortText] = Field(min_length=1, max_length=6)
    queries: list[ShortText] = Field(min_length=1, max_length=5)


class SearchHit(BaseModel):
    title: str
    url: HttpUrl


class Source(BaseModel):
    id: str
    title: str
    url: HttpUrl
    domain: str
    publication_date: date | None = None
    retrieved_at: datetime = Field(default_factory=utcnow)
    content: str = Field(min_length=40, max_length=60000)
    content_hash: str
    quality_notes: list[str] = Field(default_factory=list)


class Claim(BaseModel):
    text: str = Field(min_length=10, max_length=1500)
    source_id: str
    quote: str = Field(min_length=25, max_length=1800)
    theme: str = "Finding"
    kind: Literal["evidence", "interpretation"] = "evidence"


class Analysis(BaseModel):
    claims: list[Claim] = Field(default_factory=list, max_length=20)
    gaps: list[ShortText] = Field(default_factory=list, max_length=5)
    observations: list[ShortText] = Field(default_factory=list, max_length=8)


class Trace(BaseModel):
    agent: str
    tool: str | None = None
    status: str
    summary: str
    iteration: int = 0
    attempt: int = 1
    timestamp: datetime = Field(default_factory=utcnow)


class ResearchState(TypedDict, total=False):
    task_id: str
    question: str
    context: str
    plan: dict
    sources: list[dict]
    claims: list[dict]
    verified: list[dict]
    rejected: list[dict]
    gaps: list[str]
    observations: list[str]
    queries_done: list[str]
    iteration: int
    trace: list[dict]
    errors: list[str]
    report: str
    started_at: float
    metrics: dict
