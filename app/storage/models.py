"""Shared data models.

The first implementation uses dataclasses instead of a database ORM so the core
agent loop stays easy to test. These models map directly to the larger plan.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
from uuid import uuid4


def new_id(prefix: str) -> str:
    return "{}_{}".format(prefix, uuid4().hex[:12])


def utc_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


@dataclass
class ToolCall:
    name: str
    args: Dict[str, str]
    result: Dict[str, str]


@dataclass
class AgentRun:
    user_input: str
    response: str
    prompt_version: str
    scenario_id: str = ""
    run_id: str = field(default_factory=lambda: new_id("run"))
    session_id: str = field(default_factory=lambda: new_id("session"))
    trace_id: str = field(default_factory=lambda: new_id("trace"))
    created_at: str = field(default_factory=utc_now)
    tool_calls: List[ToolCall] = field(default_factory=list)


@dataclass
class EvalCase:
    case_id: str
    scenario_id: str
    input: str
    expected_behavior: str
    evaluator_type: str
    tags: List[str] = field(default_factory=list)


@dataclass
class EvalFailure:
    case_id: str
    scenario_id: str
    check_name: str
    message: str
    evidence_refs: List[str] = field(default_factory=list)


@dataclass
class EvalResult:
    prompt_version: str
    total_cases: int
    passed_cases: int
    failures: List[EvalFailure] = field(default_factory=list)
    experiment_id: str = field(default_factory=lambda: new_id("experiment"))

    @property
    def pass_rate(self) -> float:
        if self.total_cases == 0:
            return 0.0
        return self.passed_cases / self.total_cases


@dataclass
class TraceFinding:
    trace_id: str
    severity: str
    failure_type: str
    explanation: str
    confidence: float
    evidence_refs: List[str]
    finding_id: str = field(default_factory=lambda: new_id("finding"))


@dataclass
class PromptVersion:
    version_id: str
    system_prompt: str
    tool_policy: str
    created_at: str = field(default_factory=utc_now)
    promoted_from: Optional[str] = None


@dataclass
class PromptPatch:
    base_prompt_version: str
    proposed_prompt: str
    proposed_tool_policy: str
    rationale: str
    linked_findings: List[str]
    before_eval_result: EvalResult
    after_eval_result: EvalResult
    risk_score: float
    patch_id: str = field(default_factory=lambda: new_id("patch"))
    status: str = "pending"
    created_at: str = field(default_factory=utc_now)


@dataclass
class ApprovalDecision:
    patch_id: str
    decision: str
    reason: str = ""
    approved_by: str = "demo-user"
    timestamp: str = field(default_factory=utc_now)

