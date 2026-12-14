
import json
import re
from collections import Counter
from statistics import median

from langchain_google_genai import ChatGoogleGenerativeAI

from config import GEMINI_MODEL, DEFAULT_CURRENCY
from search import is_recent
from schemas import BatchSkillAnalysis, MarketBrief
from prompts import SKILLS_SYSTEM, BRIEF_SYSTEM


SKILL_ALIASES = {
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL",
    "js": "JavaScript", "javascript": "JavaScript",
    "ml": "Machine Learning", "machine learning": "Machine Learning",
    "llm": "Large Language Models", "large language model": "Large Language Models",
    "aws": "AWS", "amazon web services": "AWS",
    "gcp": "Google Cloud", "google cloud platform": "Google Cloud",
    "power bi": "Power BI", "pbi": "Power BI",
    "ms excel": "Excel", "microsoft excel": "Excel",
}

FALLBACK_SKILLS = [
    "Python", "SQL", "Excel", "Power BI", "Tableau", "Java", "JavaScript",
    "TypeScript", "React", "Node.js", "AWS", "Azure", "Google Cloud",
    "Docker", "Kubernetes", "Git", "Machine Learning", "Deep Learning",
    "Generative AI", "Large Language Models", "LangChain", "LangGraph",
    "Pandas", "NumPy", "scikit-learn", "TensorFlow", "PyTorch",
    "FastAPI", "Django", "PostgreSQL", "MySQL", "MongoDB", "REST API",
]


def _salary_values(postings):
    mins, maxs, midpoints = [], [], []

    for p in postings:
        lo, hi = p.get("salary_min"), p.get("salary_max")

        try:
            lo = float(lo) if lo is not None else None
            hi = float(hi) if hi is not None else None
        except (ValueError, TypeError):
            continue

        if lo is not None and hi is not None and lo > 0 and hi > 0:
            mins.append(lo)
            maxs.append(hi)
            midpoints.append((lo + hi) / 2)
        elif lo is not None and lo > 0:
            mins.append(lo)
            maxs.append(lo)
            midpoints.append(lo)
        elif hi is not None and hi > 0:
            mins.append(hi)
            maxs.append(hi)
            midpoints.append(hi)

    if not midpoints:
        return {
            "disclosed_count": 0,
            "disclosure_share_pct": 0,
            "median": None,
            "middle_50_min": None,
            "middle_50_max": None,
        }

    ordered = sorted(midpoints)
    q1 = ordered[int((len(ordered) - 1) * 0.25)]
    q3 = ordered[int((len(ordered) - 1) * 0.75)]

    return {
        "disclosed_count": len(midpoints),
        "disclosure_share_pct": round(
            100 * len(midpoints) / max(1, len(postings)), 1
        ),
        "median": round(median(midpoints), 2),
        "middle_50_min": round(q1, 2),
        "middle_50_max": round(q3, 2),
    }


def _fallback_skill_counts(postings):
    counts = Counter()

    for p in postings:
        text = (
            p.get("title", "") + " " + p.get("description", "")
        ).lower()

        found = set()

        for skill in FALLBACK_SKILLS:
            if re.search(
                r"(?<![a-z0-9])" + re.escape(skill.lower()) + r"(?![a-z0-9])",
                text,
            ):
                found.add(SKILL_ALIASES.get(skill.lower(), skill))

        for alias, canonical in SKILL_ALIASES.items():
            if re.search(
                r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])",
                text,
            ):
                found.add(canonical)

        counts.update(found)

    return counts


def analyse_market(postings, role, location, currency):
    llm = ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        temperature=0,
    )

    # Extract skills in batches to avoid sending too many descriptions at once.
    extracted = []

    for start in range(0, len(postings), 20):
        batch = postings[start:start + 20]

        compact = [{
            "posting_id": str(p.get("id") or f"row-{start+i}"),
            "title": p.get("title", ""),
            "description": (p.get("description") or "")[:3500],
        } for i, p in enumerate(batch)]

        try:
            parser = llm.with_structured_output(BatchSkillAnalysis)

            result = parser.invoke([
                ("system", SKILLS_SYSTEM),
                ("human", json.dumps(compact, ensure_ascii=False)),
            ])

            extracted.extend(result.items)

        except Exception as exc:
            print(f"Gemini skill extraction failed: {exc}")

    counts = Counter()

    if extracted:
        for item in extracted:
            normalized = set()

            for skill in item.skills:
                key = skill.strip().lower()
                normalized.add(SKILL_ALIASES.get(key, skill.strip()))

            counts.update(normalized)
    else:
        counts = _fallback_skill_counts(postings)

    salary = _salary_values(postings)

    employers = Counter(
        p.get("company", "Not disclosed")
        for p in postings
        if p.get("company")
    )

    recent_count = sum(
        1 for p in postings
        if is_recent(p.get("created", ""), days=30)
    )

    skill_list = [
        {"skill": k, "posting_count": v}
        for k, v in counts.most_common(15)
    ]

    analysis = {
        "total_postings": len(postings),
        "postings_created_within_30_days": recent_count,
        "top_employers": [
            {"employer": k, "posting_count": v}
            for k, v in employers.most_common(10)
        ],
        "salary": salary,
        "currency": currency,
        "skills": skill_list,
    }

    brief_model = llm.with_structured_output(MarketBrief)

    evidence = {
        "role": role,
        "location": location,
        "computed_market_data": analysis,
        "sample_postings": [{
            "title": p.get("title"),
            "company": p.get("company"),
            "location": p.get("location"),
            "description": (p.get("description") or "")[:700],
            "url": p.get("url"),
        } for p in postings[:12]],
    }

    brief = brief_model.invoke([
        ("system", BRIEF_SYSTEM),
        ("human", json.dumps(evidence, ensure_ascii=False)),
    ])

    return analysis, brief.model_dump()
