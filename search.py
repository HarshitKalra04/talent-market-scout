from datetime import datetime, timezone
from typing import Any


def deduplicate(postings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    unique = []
    for p in postings:
        key = str(p.get("id") or "").strip()
        if not key:
            key = "|".join([
                str(p.get("title", "")).lower().strip(),
                str(p.get("company", "")).lower().strip(),
                str(p.get("location", "")).lower().strip(),
            ])
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique



def is_recent(created: str, days: int = 30) -> bool:
    if not created:
        return False

    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        age = datetime.now(timezone.utc) - dt

        # Allow a one-day clock difference, but exclude older future dates.
        from datetime import timedelta
        return timedelta(days=-1) <= age <= timedelta(days=days)

    except (ValueError, TypeError):
        return False
