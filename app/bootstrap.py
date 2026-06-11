"""Application wiring."""

import logging

from app.agents.quality_monitor import QualityMonitor
from app.agents.support_agent import SupportAgent
from app.arize.phoenix_mcp import PhoenixMcpClient
from app.arize.tracing import init_tracing
from app.config import load_settings
from app.evals.runner import EvalRunner
from app.logging_config import setup_logging
from app.prompts.registry import seed_prompt_registry
from app.storage.repository import InMemoryRepository

settings = load_settings()
setup_logging()
logger = logging.getLogger(__name__)

# ── Phoenix tracing ─────────────────────────────────────────────────
init_tracing(settings.phoenix_base_url, settings.phoenix_project_name)

# ── Gemini client (optional) ────────────────────────────────────────
gemini_client = None
if settings.use_gemini and settings.gemini_api_key:
    try:
        from google import genai
        gemini_client = genai.Client(api_key=settings.gemini_api_key)
        logger.info("Gemini client initialized (model=%s)", settings.gemini_model)
    except Exception as e:
        logger.warning("Failed to initialize Gemini client: %s. Using deterministic mode.", e)

# ── Core objects ────────────────────────────────────────────────────
repo = InMemoryRepository()
seed_prompt_registry(repo)

support_agent = SupportAgent(
    gemini_client=gemini_client,
    model_name=settings.gemini_model,
    fallback_model=settings.gemini_fallback_model
)
eval_runner = EvalRunner(support_agent)
quality_monitor = QualityMonitor(
    repo, eval_runner,
    gemini_client=gemini_client,
    model_name=settings.gemini_model,
    fallback_model=settings.gemini_fallback_model
)

# ── Phoenix MCP ─────────────────────────────────────────────────────
phoenix_mcp = PhoenixMcpClient(
    phoenix_base_url=settings.phoenix_base_url,
    phoenix_api_key=settings.phoenix_api_key,
)
phoenix_mcp.discover_capabilities()


def reset_demo_state() -> None:
    repo.reset()
    repo.current_prompt_version_id = "v1_bad_baseline"
