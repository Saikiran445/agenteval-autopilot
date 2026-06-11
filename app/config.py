"""Configuration helpers for the AgentEval Autopilot app."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "AgentEval Autopilot"
    environment: str = "local"
    google_cloud_project: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    use_gemini: bool = False
    phoenix_base_url: str = ""
    phoenix_api_key: str = ""
    phoenix_project_name: str = "agenteval-autopilot"
    require_human_approval: bool = True


def load_settings() -> Settings:
    # Load .env file if python-dotenv is available
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    return Settings(
        environment=os.getenv("APP_ENV", "local"),
        google_cloud_project=os.getenv("GOOGLE_CLOUD_PROJECT", ""),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash"),
        gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite"),
        use_gemini=os.getenv("USE_GEMINI", "false").lower() in {"1", "true", "yes"},
        phoenix_base_url=os.getenv("PHOENIX_BASE_URL", ""),
        phoenix_api_key=os.getenv("PHOENIX_API_KEY", ""),
        phoenix_project_name=os.getenv("PHOENIX_PROJECT_NAME", "agenteval-autopilot"),
        require_human_approval=os.getenv("REQUIRE_HUMAN_APPROVAL", "true").lower()
        not in {"0", "false", "no"},
    )
