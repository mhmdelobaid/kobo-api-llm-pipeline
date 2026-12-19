"""Turn raw Kobo records into flat rows with clean column names."""
import json

DROP_PREFIXES = ("_attachments", "_geolocation", "_tags", "_notes", "_validation_status",
                 "_xform_id_string", "meta/", "formhub/")


def flatten(record: dict) -> dict:
    """'group_a/households' -> 'households'; drop Kobo system noise; serialise lists and dicts."""
    row = {}
    for key, value in record.items():
        if key.startswith(DROP_PREFIXES):
            continue
        short = key.split("/")[-1]
        row[short] = json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
    return row


def summarise(rows: list[dict]) -> dict:
    by_state: dict[str, int] = {}
    for r in rows:
        by_state[r.get("state", "unknown")] = by_state.get(r.get("state", "unknown"), 0) + 1
    by_urgency: dict[str, int] = {}
    for r in rows:
        u = r.get("ai_urgency", "untagged")
        by_urgency[u] = by_urgency.get(u, 0) + 1
    return {
        "submissions": len(rows),
        "by_state": by_state,
        "urgent_need_reported": sum(1 for r in rows if r.get("has_urgent_need") == "yes"),
        "individuals_served": sum(int(r.get("individuals") or 0) for r in rows),
        "ai_urgency": by_urgency,
    }
