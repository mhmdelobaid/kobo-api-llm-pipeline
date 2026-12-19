import json

from kobo_pipeline.kobo_client import fetch_submissions


class FakeResp:
    def __init__(self, body): self.body = body
    def raise_for_status(self): pass
    def json(self): return self.body


class FakeSession:
    """Two pages: the client must follow `next` and send the incremental query only on the first call."""
    def __init__(self): self.calls = []
    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, params, headers))
        if len(self.calls) == 1:
            return FakeResp({"next": "https://kf.example/api/v2/assets/abc/data/?page=2",
                             "results": [{"_submission_time": "2026-12-20T09:00:00"}]})
        return FakeResp({"next": None, "results": [{"_submission_time": "2026-12-20T08:00:00"}]})


def test_pagination_auth_and_incremental_query():
    s = FakeSession()
    rows = fetch_submissions("https://kf.example", "abc", "TOKEN", since="2026-12-19T00:00:00", session=s)
    assert [r["_submission_time"] for r in rows] == ["2026-12-20T08:00:00", "2026-12-20T09:00:00"]  # sorted
    first_url, first_params, headers = s.calls[0]
    assert first_url == "https://kf.example/api/v2/assets/abc/data/"
    assert json.loads(first_params["query"]) == {"_submission_time": {"$gt": "2026-12-19T00:00:00"}}
    assert headers["Authorization"] == "Token TOKEN"
    assert s.calls[1][1] is None   # next URL already carries the query
