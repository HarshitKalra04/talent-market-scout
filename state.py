from typing import Any, TypedDict


class ScoutState(TypedDict, total=False):
    # Original and clarified hiring request
    role: str
    location: str
    seniority: str
    work_mode: str
    currency: str
    clarification_answers: dict[str, str]
    clarification_questions: list[str]
    searched_titles: list[str]
    # Search workflow
    is_clear: bool
    search_titles: list[str]
    search_plan: dict[str, Any]
    postings: list[dict[str, Any]]
    retries: int
    target_postings: int
    search_notes: list[str]

    # Analysis and final deliverables
    analysis: dict[str, Any]
    report: dict[str, Any]
    markdown_report: str
    errors: list[str]
