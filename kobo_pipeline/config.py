"""Settings, read from environment variables (see .env.example)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    kobo_server: str
    kobo_token: str
    kobo_asset_uid: str
    anthropic_api_key: str | None
    llm_model: str
    sheet_id: str | None
    sheet_tab: str
    google_service_account_json: str | None

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            kobo_server=os.environ.get("KOBO_SERVER", "https://kf.kobotoolbox.org").rstrip("/"),
            kobo_token=os.environ.get("KOBO_TOKEN", ""),
            kobo_asset_uid=os.environ.get("KOBO_ASSET_UID", ""),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            llm_model=os.environ.get("LLM_MODEL", "claude-haiku-5-5"),
            sheet_id=os.environ.get("GOOGLE_SHEET_ID") or None,
            sheet_tab=os.environ.get("GOOGLE_SHEET_TAB", "submissions"),
            google_service_account_json=os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") or None,
        )
