from kobo_pipeline.transform import flatten, summarise


def test_flatten_strips_groups_and_system_fields():
    raw = {"_id": 1, "group_a/households": "12", "meta/instanceID": "uuid:x",
           "_attachments": [], "_geolocation": [None, None], "state": "khartoum"}
    assert flatten(raw) == {"_id": 1, "households": "12", "state": "khartoum"}


def test_flatten_serialises_nested_values_keeping_arabic():
    row = flatten({"tags_custom": {"note": "مياه"}})
    assert row["tags_custom"] == '{"note": "مياه"}'


def test_summarise_counts():
    rows = [{"state": "khartoum", "individuals": "10", "has_urgent_need": "yes", "ai_urgency": "high"},
            {"state": "khartoum", "individuals": "5", "has_urgent_need": "no", "ai_urgency": "none"}]
    s = summarise(rows)
    assert s["submissions"] == 2 and s["individuals_served"] == 15
    assert s["urgent_need_reported"] == 1 and s["ai_urgency"] == {"high": 1, "none": 1}
