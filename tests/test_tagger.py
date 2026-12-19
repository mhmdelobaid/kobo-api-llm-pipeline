from kobo_pipeline.tagger import EMPTY, UNPARSED, RulesTagger, detect_language, parse_tags


def test_parse_valid_json_and_code_fences():
    assert parse_tags('{"theme":"water","urgency":"high","language":"ar"}') == {"theme": "water", "urgency": "high", "language": "ar"}
    assert parse_tags('```json\n{"theme":"food","urgency":"medium","language":"en"}\n```')["theme"] == "food"


def test_parse_rejects_bad_or_out_of_list_values():
    assert parse_tags("not json") == UNPARSED
    assert parse_tags('{"theme":"weather","urgency":"high","language":"en"}') == UNPARSED


def test_language_detection():
    assert detect_language("نحتاج مياه") == "ar"
    assert detect_language("we need water") == "en"


def test_rules_tagger_handles_arabic_and_empty():
    t = RulesTagger()
    assert t.tag("") == EMPTY
    tags = t.tag("نحتاج مياه شرب بشكل عاجل")
    assert tags == {"theme": "water", "urgency": "high", "language": "ar"}
