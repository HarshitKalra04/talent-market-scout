
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt

from langchain_google_genai import ChatGoogleGenerativeAI

from config import GEMINI_MODEL, TARGET_POSTINGS, DEFAULT_CURRENCY
from state import ScoutState
from schemas import SearchPlan
from prompts import PLAN_SYSTEM, TOOL_CALL_SYSTEM
from tools import search_jobs
from search import deduplicate
from analysis import analyse_market


def _model():
    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
    )


# --------------------------------------------------
# 1. INTAKE NODE
# --------------------------------------------------

def intake_node(state: ScoutState):
    role = (state.get("role") or "").strip()
    location = (state.get("location") or "").strip()

    vague_roles = {
        "engineer",
        "developer",
        "analyst",
        "manager",
        "designer",
        "specialist",
    }

    is_clear = bool(
        role and location and role.lower() not in vague_roles
    )

    questions = []

    if not is_clear:
        if not role:
            questions.append(
                "What job role or specialisation should I research?"
            )
        elif role.lower() in vague_roles:
            questions.append(
                f"What type of {role.lower()} do you mean "
                "(for example, software, data, civil, or mechanical)?"
            )

        if not location:
            questions.append(
                "Which city, region or country should I search?"
            )

    return {
        "is_clear": is_clear,
        "clarification_questions": questions,
    }


# --------------------------------------------------
# 2. HUMAN-IN-THE-LOOP CLARIFICATION NODE
# --------------------------------------------------

def clarify_node(state: ScoutState):
    payload = {
        "message": "I need a little more detail before searching.",
        "questions": state.get("clarification_questions", []),
        "current_request": {
            "role": state.get("role", ""),
            "location": state.get("location", ""),
        },
    }

    answers = interrupt(payload)

    answers = (
        answers
        if isinstance(answers, dict)
        else {"details": str(answers)}
    )

    role = answers.get("role") or state.get("role", "")
    location = answers.get("location") or state.get("location", "")
    extra = answers.get("details", "")

    if extra:
        role = role or extra

    vague_roles = {
        "engineer",
        "developer",
        "analyst",
        "manager",
        "designer",
        "specialist",
    }

    return {
        "role": role,
        "location": location,
        "seniority": answers.get(
            "seniority", state.get("seniority", "")
        ),
        "work_mode": answers.get(
            "work_mode", state.get("work_mode", "")
        ),
        "currency": answers.get(
            "currency", state.get("currency", DEFAULT_CURRENCY)
        ),
        "clarification_answers": {
            k: str(v) for k, v in answers.items()
        },
        "is_clear": bool(
            role and location and role.strip().lower() not in vague_roles
        ),
    }


def route_clarity(
    state: ScoutState,
) -> Literal["clarify", "plan"]:
    return "plan" if state.get("is_clear") else "clarify"


# --------------------------------------------------
# 3. SEARCH PLANNING NODE
# --------------------------------------------------

def plan_node(state: ScoutState):
    planner = _model().with_structured_output(SearchPlan)

    request = {
        "role": state.get("role"),
        "location": state.get("location"),
        "seniority": state.get("seniority", ""),
        "work_mode": state.get("work_mode", ""),
        "target_postings": state.get(
            "target_postings", TARGET_POSTINGS
        ),
    }

    plan = planner.invoke([
        ("system", PLAN_SYSTEM),
        ("human", str(request)),
    ])

    return {
        "search_titles": plan.title_variants,
        "search_plan": plan.model_dump(),
        "target_postings": state.get(
            "target_postings", plan.target_postings
        ),
        "retries": 0,
        "searched_titles": [],
        "search_notes": [
            f"Search plan: {', '.join(plan.title_variants)}"
        ],
    }


# --------------------------------------------------
# 4. JOB SEARCH NODE
# --------------------------------------------------

def fetch_node(state: ScoutState):
    # Bind the Adzuna search tool to Gemini.
    llm_with_tool = _model().bind_tools(
        [search_jobs],
        tool_choice="any",
    )

    titles = state.get("search_titles", []) or [
        state.get("role", "")
    ]

    existing = list(state.get("postings", []))
    new_results = []
    notes = list(state.get("search_notes", []))
    searched = list(state.get("searched_titles", []))

    searched_set = {
        item.lower().strip() for item in searched
    }

    # Avoid repeating searches from earlier passes.
    pending_titles = [
        title for title in titles
        if title and title.lower().strip() not in searched_set
    ]

    for title in pending_titles[:6]:
        prompt = [
            ("system", TOOL_CALL_SYSTEM),
            (
                "human",
                f"Search title: {title}\n"
                f"Location: {state.get('location')}\n"
                "Call search_jobs with these values.",
            ),
        ]

        try:
            response = llm_with_tool.invoke(prompt)

            calls = getattr(response, "tool_calls", []) or []

            if not calls:
                notes.append(
                    f"Gemini did not call search_jobs for '{title}'."
                )

            for call in calls:
                if call.get("name") == "search_jobs":
                    result = search_jobs.invoke(
                        call.get("args", {})
                    )

                    new_results.extend(
                        result.get("results", [])
                    )

        except Exception as exc:
            notes.append(
                f"Tool call failed for '{title}': "
                f"{type(exc).__name__}: {exc}"
            )

        searched.append(title)

    combined = deduplicate(existing + new_results)

    notes.append(
        f"Fetched {len(new_results)} raw results in this pass; "
        f"{len(combined)} unique postings total."
    )

    return {
        "postings": combined,
        "searched_titles": searched,
        "search_notes": notes,
    }


# --------------------------------------------------
# 5. SEARCH BROADENING NODE
# --------------------------------------------------

def broaden_node(state: ScoutState):
    retries = state.get("retries", 0) + 1

    titles = list(state.get("search_titles", []))
    role = state.get("role", "").strip()

    if retries == 1:
        additions = [role]
    else:
        additions = [
            f"Entry Level {role}",
            f"Junior {role}",
        ]

    existing = {
        title.lower().strip() for title in titles
    }

    for title in additions:
        if title and title.lower().strip() not in existing:
            titles.append(title)
            existing.add(title.lower().strip())

    return {
        "search_titles": titles,
        "retries": retries,
        "search_notes": list(
            state.get("search_notes", [])
        ) + [
            f"Broadening attempt {retries}/2: "
            "added alternative search terms."
        ],
    }


# --------------------------------------------------
# 6. CONDITIONAL SEARCH ROUTING
# --------------------------------------------------

def route_enough(
    state: ScoutState,
) -> Literal["broaden", "analyse"]:

    count = len(state.get("postings", []))
    target = state.get("target_postings", TARGET_POSTINGS)
    retries = state.get("retries", 0)

    return (
        "broaden"
        if count < target and retries < 2
        else "analyse"
    )


# --------------------------------------------------
# 7. MARKET ANALYSIS NODE
# --------------------------------------------------

def analyse_node(state: ScoutState):
    postings = state.get("postings", [])

    analysis, report = analyse_market(
        postings,
        state.get("role", ""),
        state.get("location", ""),
        state.get("currency", DEFAULT_CURRENCY),
    )

    notes = list(state.get("search_notes", []))

    notes.append(
        f"Final analysis used {len(postings)} unique postings "
        f"after {state.get('retries', 0)} broadening attempt(s)."
    )

    # Keep the report aligned with the actual user request.
    report["role"] = state.get("role", "")
    report["location"] = state.get("location", "")

    recommendations = report.get("recommendations", {})
    recommendations["suggested_job_title"] = state.get("role", "")
    report["recommendations"] = recommendations

    report["run_notes"] = notes

    return {
        "analysis": analysis,
        "report": report,
    }


# --------------------------------------------------
# 8. MARKDOWN REPORT GENERATION NODE
# --------------------------------------------------

def write_node(state: ScoutState):
    report = state.get("report", {})
    analysis = state.get("analysis", {})

    salary = analysis.get("salary", {})
    currency = analysis.get("currency", DEFAULT_CURRENCY)

    lines = [
        f"# Talent Market Brief: "
        f"{report.get('role', state.get('role'))} — "
        f"{report.get('location', state.get('location'))}",
        "",
        report.get("summary", ""),
        "",
        f"## Hiring outlook: "
        f"{report.get('hiring_outlook', 'Competitive')}",
        report.get("hiring_outlook_reason", ""),
        "",
        "## Market snapshot",
        f"- Unique postings analysed: "
        f"{analysis.get('total_postings', 0)}",
        f"- Salary disclosure: "
        f"{salary.get('disclosure_share_pct', 0)}% "
        f"({salary.get('disclosed_count', 0)} postings)",
        f"- Median disclosed salary midpoint: "
        f"{salary.get('median') if salary.get('median') is not None else 'Not available'} "
        f"{currency}",
        f"- Middle 50% salary midpoint range: "
        f"{salary.get('middle_50_min') if salary.get('middle_50_min') is not None else 'Not available'}–"
        f"{salary.get('middle_50_max') if salary.get('middle_50_max') is not None else 'Not available'} "
        f"{currency}",
        "",
        "## Insights",
    ]

    for item in report.get("insights", []):
        lines.append(
            f"- **{item.get('confidence')}** — "
            f"{item.get('finding')} "
            f"(n={item.get('postings_behind')}). "
            f"{item.get('caveat', '')}"
        )

    rec = report.get("recommendations", {})

    lines += [
        "",
        "## Recommendations",
        f"- Suggested title: "
        f"{rec.get('suggested_job_title', '')}",
        f"- Suggested salary band: "
        f"{rec.get('suggested_salary_band', '')}",
        f"- Skills to highlight: "
        f"{', '.join(rec.get('top_skills', []))}",
        "",
        "## Top requested skills",
    ]

    for item in analysis.get("skills", [])[:10]:
        lines.append(
            f"- {item['skill']}: {item['posting_count']} postings"
        )

    lines += ["", "## Top employers"]

    for item in analysis.get("top_employers", [])[:8]:
        lines.append(
            f"- {item['employer']}: {item['posting_count']} postings"
        )

    lines += ["", "## Run notes"]

    lines.extend([
        f"- {note}"
        for note in report.get("run_notes", [])
    ])

    lines += [
        "",
        "> Salary figures are based only on postings with usable "
        "salary fields. Treat the results as directional; job-board "
        "coverage and salary disclosure may be incomplete.",
    ]

    return {
        "markdown_report": "\n".join(lines)
    }


# --------------------------------------------------
# 9. BUILD LANGGRAPH WORKFLOW
# --------------------------------------------------

def build_graph():
    builder = StateGraph(ScoutState)

    builder.add_node("intake", intake_node)
    builder.add_node("clarify", clarify_node)
    builder.add_node("plan", plan_node)
    builder.add_node("fetch", fetch_node)
    builder.add_node("broaden", broaden_node)
    builder.add_node("analyse", analyse_node)
    builder.add_node("write", write_node)

    builder.add_edge(START, "intake")

    builder.add_conditional_edges(
        "intake",
        route_clarity,
        {
            "clarify": "clarify",
            "plan": "plan",
        },
    )

    builder.add_edge("clarify", "plan")
    builder.add_edge("plan", "fetch")

    builder.add_conditional_edges(
        "fetch",
        route_enough,
        {
            "broaden": "broaden",
            "analyse": "analyse",
        },
    )

    builder.add_edge("broaden", "fetch")
    builder.add_edge("analyse", "write")
    builder.add_edge("write", END)

    return builder.compile(
        checkpointer=MemorySaver()
    )
