from pydantic import BaseModel, Field
from typing import Literal


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(description="3 to 6 realistic job title variants")
    location: str
    date_range_days: int = Field(default=30, ge=1, le=365)
    target_postings: int = Field(default=30, ge=5, le=100)
    rationale: str


class PostingSkillExtraction(BaseModel):
    posting_id: str
    skills: list[str] = Field(default_factory=list)


class BatchSkillAnalysis(BaseModel):
    items: list[PostingSkillExtraction]


class Insight(BaseModel):
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    postings_behind: int = Field(ge=0)
    caveat: str = ""


class Recommendations(BaseModel):
    suggested_job_title: str
    suggested_salary_band: str
    top_skills: list[str]


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    hiring_outlook_reason: str
    run_notes: list[str]
