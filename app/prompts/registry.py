"""Prompt version registry."""

from app.prompts.versions import BAD_BASELINE_PROMPT, BAD_BASELINE_TOOL_POLICY
from app.storage.models import PromptVersion
from app.storage.repository import InMemoryRepository


def seed_prompt_registry(repo: InMemoryRepository) -> None:
    if "v1_bad_baseline" in repo.prompt_versions:
        return
    repo.save_prompt_version(
        PromptVersion(
            version_id="v1_bad_baseline",
            system_prompt=BAD_BASELINE_PROMPT,
            tool_policy=BAD_BASELINE_TOOL_POLICY,
        ),
        promote=True,
    )


def create_candidate_version_id(base_version_id: str) -> str:
    if base_version_id.startswith("v") and "_" in base_version_id:
        return "v2_agent_improved"
    return "{}_candidate".format(base_version_id)

