"""Pydantic schemas. Every LLM output goes through one of these (no free-text parsing)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
Outlook = Literal["Favourable", "Competitive", "Hard to fill"]


# ---------- Step 1/2: intake ----------
class ParsedRequest(BaseModel):
    role: str = Field(description="Job role, e.g. 'Data Analyst'")
    location: str = Field(description="City / region, e.g. 'Bangalore'")
    country_code: str = Field(description="Lowercase ISO alpha-2 code of an Adzuna market, e.g. 'in'")
    seniority: Optional[str] = None
    remote_preference: Optional[Literal["remote", "onsite", "hybrid", "any"]] = None
    currency: Optional[str] = None
    is_clear: bool = Field(description="False only if a clarification would materially change the search")
    clarifying_questions: list[str] = Field(default_factory=list, description="1-3 questions if not clear")
    assumptions: list[str] = Field(default_factory=list)


# ---------- Step 3: plan ----------
class SearchPlan(BaseModel):
    title_variants: list[str] = Field(description="3-5 job title variants to search")
    where: str
    country_code: str
    max_days_old: int = 30
    target_postings: int = 150
    min_relevant: int = 20
    rationale: str = ""


# ---------- Step 4: batch analysis ----------
class PostingTag(BaseModel):
    id: str
    relevant: bool = Field(description="Is this posting really for the requested role?")
    skills: list[str] = Field(default_factory=list)


class BatchAnalysis(BaseModel):
    postings: list[PostingTag]


# ---------- Step 5: brief ----------
class DraftInsight(BaseModel):
    statement: str
    category: Literal["demand", "compensation", "skills", "other"]
    n_postings: int = Field(description="Number of postings this statement is based on")


class BriefDraft(BaseModel):
    """What the LLM writes. Numbers, salary band and confidence are filled/validated in code."""
    summary: str
    insights: list[DraftInsight]
    suggested_title: str
    top_skills: list[str]
    outlook: Outlook
    outlook_reason: str


class Insight(DraftInsight):
    confidence: Confidence
    confidence_reason: str


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: str
    top_skills: list[str]


class HiringOutlook(BaseModel):
    rating: Outlook
    reason: str


class QA(BaseModel):
    question: str
    answer: str


class RunNotes(BaseModel):
    questions_and_answers: list[QA]
    postings_fetched: int
    postings_analysed: int
    postings_relevant: int
    retries_used: int
    search_calls: list[str]
    assumptions: list[str]


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
