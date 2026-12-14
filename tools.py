import requests
from langchain_core.tools import tool
from config import required_env, ADZUNA_COUNTRY, RESULTS_PER_QUERY


def _fetch_adzuna(query: str, location: str, page: int = 1, results_per_page: int = RESULTS_PER_QUERY):
    app_id = required_env("ADZUNA_APP_ID")
    app_key = required_env("ADZUNA_APP_KEY")
    url = f"https://api.adzuna.com/v1/api/jobs/{ADZUNA_COUNTRY}/search/{page}"
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": min(max(results_per_page, 1), 50),
        "what": query,
        "where": location,
        "content-type": "application/json",
        "sort_by": "date",
    }
    response = requests.get(url, params=params, timeout=25)
    response.raise_for_status()
    payload = response.json()
    normalized = []
    for item in payload.get("results", []):
        loc = item.get("location") or {}
        company = item.get("company") or {}
        normalized.append({
            "id": str(item.get("id") or ""),
            "title": item.get("title") or "",
            "company": company.get("display_name") or "Not disclosed",
            "location": loc.get("display_name") or location,
            "description": item.get("description") or "",
            "url": item.get("redirect_url") or "",
            "created": item.get("created") or "",
            "salary_min": item.get("salary_min"),
            "salary_max": item.get("salary_max"),
            "salary_is_predicted": item.get("salary_is_predicted"),
            "contract_type": item.get("contract_type"),
            "category": (item.get("category") or {}).get("label"),
            "source": "Adzuna",
        })
    return {"count": payload.get("count", len(normalized)), "results": normalized}


@tool
def search_jobs(query: str, location: str, page: int = 1) -> dict:
    """Search real job advertisements using Adzuna. Inputs: a job-title query, location, and page number."""
    return _fetch_adzuna(query=query, location=location, page=page)
