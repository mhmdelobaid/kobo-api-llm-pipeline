"""Tag free-text needs reports (Arabic or English) with theme, urgency and language.

Two taggers share one interface:
- LLMTagger calls the Anthropic Messages API (used in real runs).
- RulesTagger is a small keyword fallback for offline demos and tests. It is not meant to be accurate.
"""
import json
import re
import time

import requests

THEMES = ["water", "food", "health", "shelter", "protection", "cash", "education", "other", "none"]
URGENCY = ["high", "medium", "low", "none"]
EMPTY = {"theme": "none", "urgency": "none", "language": "none"}
UNPARSED = {"theme": "unparsed", "urgency": "unknown", "language": "unknown"}

SYSTEM_PROMPT = (
    "You tag humanitarian needs reports written in Arabic (often Sudanese dialect) or English. "
    "Reply with JSON only, no prose: "
    '{"theme": one of ' + json.dumps(THEMES) + ', "urgency": one of ' + json.dumps(URGENCY) +
    ', "language": "ar" or "en"}. '
    "Urgency is high when lives or health are at immediate risk, or a basic service has stopped."
)


def parse_tags(text: str) -> dict:
    """Parse the model's reply. Anything invalid becomes UNPARSED so a person reviews it."""
    try:
        data = json.loads(re.sub(r"```(?:json)?", "", text).strip())
    except (json.JSONDecodeError, TypeError):
        return dict(UNPARSED)
    if data.get("theme") not in THEMES or data.get("urgency") not in URGENCY or data.get("language") not in ("ar", "en"):
        return dict(UNPARSED)
    return {"theme": data["theme"], "urgency": data["urgency"], "language": data["language"]}


def detect_language(text: str) -> str:
    return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"


class LLMTagger:
    name = "llm"

    def __init__(self, api_key: str, model: str, session: requests.Session | None = None, pause: float = 0.2):
        self.api_key, self.model, self.pause = api_key, model, pause
        self.http = session or requests.Session()

    def tag(self, text: str) -> dict:
        if not text or not text.strip():
            return dict(EMPTY)
        resp = self.http.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": self.model, "max_tokens": 150, "system": SYSTEM_PROMPT,
                  "messages": [{"role": "user", "content": text}]},
            timeout=60,
        )
        resp.raise_for_status()
        time.sleep(self.pause)
        blocks = resp.json().get("content", [])
        return parse_tags(blocks[0].get("text", "") if blocks else "")


class RulesTagger:
    """Keyword fallback for offline demos. Clearly labelled in the output as 'rules', never as AI."""
    name = "rules"
    KEYWORDS = {
        "water": ["water", "well", "مياه", "مويه", "آبار", "بئر"],
        "food": ["food", "flour", "oil", "kitchen", "طعام", "دقيق", "زيت", "مطبخ", "تكية"],
        "health": ["health", "medicine", "clinic", "دواء", "أدوية", "صحي", "مستشفى", "علاج"],
        "shelter": ["shelter", "tent", "مأوى", "خيام", "سكن"],
        "protection": ["violence", "protection", "عنف", "حماية"],
        "cash": ["cash", "money", "نقد", "مال"],
    }
    HIGH = ["urgent", "no ", "ran out", "stopped", "عاجل", "بدون", "متوقف", "نفد"]

    def tag(self, text: str) -> dict:
        if not text or not text.strip():
            return dict(EMPTY)
        low = text.lower()
        theme = next((t for t, words in self.KEYWORDS.items() if any(w in low for w in words)), "other")
        urgency = "high" if any(w in low for w in self.HIGH) else "medium"
        return {"theme": theme, "urgency": urgency, "language": detect_language(text)}
