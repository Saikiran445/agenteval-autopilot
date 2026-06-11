"""In-memory repository for the MVP."""

from typing import Dict, List, Optional

from app.storage.models import AgentRun, ApprovalDecision, PromptPatch, PromptVersion


class InMemoryRepository:
    def __init__(self) -> None:
        self.runs: Dict[str, AgentRun] = {}
        self.prompt_versions: Dict[str, PromptVersion] = {}
        self.current_prompt_version_id: str = ""
        self.patches: Dict[str, PromptPatch] = {}
        self.approvals: List[ApprovalDecision] = []

    def reset(self) -> None:
        self.runs.clear()
        self.patches.clear()
        self.approvals.clear()

    def save_run(self, run: AgentRun) -> AgentRun:
        self.runs[run.run_id] = run
        return run

    def list_runs(self) -> List[AgentRun]:
        return sorted(self.runs.values(), key=lambda run: run.created_at, reverse=True)

    def save_prompt_version(self, prompt: PromptVersion, promote: bool = False) -> PromptVersion:
        self.prompt_versions[prompt.version_id] = prompt
        if promote or not self.current_prompt_version_id:
            self.current_prompt_version_id = prompt.version_id
        return prompt

    def get_current_prompt(self) -> PromptVersion:
        return self.prompt_versions[self.current_prompt_version_id]

    def get_prompt(self, version_id: str) -> PromptVersion:
        return self.prompt_versions[version_id]

    def promote_prompt(self, version_id: str) -> None:
        if version_id not in self.prompt_versions:
            raise KeyError("Unknown prompt version: {}".format(version_id))
        self.current_prompt_version_id = version_id

    def save_patch(self, patch: PromptPatch) -> PromptPatch:
        self.patches[patch.patch_id] = patch
        return patch

    def latest_patch(self) -> Optional[PromptPatch]:
        if not self.patches:
            return None
        return sorted(self.patches.values(), key=lambda patch: patch.created_at)[-1]

    def save_approval(self, decision: ApprovalDecision) -> ApprovalDecision:
        self.approvals.append(decision)
        return decision

