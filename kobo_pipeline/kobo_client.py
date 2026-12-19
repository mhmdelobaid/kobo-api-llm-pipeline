"""KoboToolbox REST API (v2) client: incremental pull with pagination."""
import json

import requests


def fetch_submissions(server: str, asset_uid: str, token: str, since: str | None = None,
                      page_size: int = 1000, session: requests.Session | None = None) -> list[dict]:
    """Return every submission newer than `since` (UTC, e.g. '2026-12-20T08:00:00'), following `next` links."""
    http = session or requests.Session()
    url = f"{server}/api/v2/assets/{asset_uid}/data/"
    params: dict | None = {"format": "json", "limit": page_size}
    if since:
        params["query"] = json.dumps({"_submission_time": {"$gt": since}})
    headers = {"Authorization": f"Token {token}"}

    results: list[dict] = []
    while url:
        resp = http.get(url, params=params, headers=headers, timeout=60)
        resp.raise_for_status()
        body = resp.json()
        results.extend(body.get("results", []))
        url = body.get("next")   # already carries the query string
        params = None
    return sorted(results, key=lambda r: r.get("_submission_time", ""))
