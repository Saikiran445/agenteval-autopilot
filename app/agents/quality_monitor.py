"""Quality monitor agent.

The MVP creates a deterministic patch from eval failures. When USE_GEMINI=true,
the monitor calls Gemini to analyze failures and generate a prompt/tool-policy
patch with structured JSON output.
"""

import json
import logging
from typing import Any, List, Optional

from app.evals.runner import EvalRunner
from app.prompts.registry import create_candidate_version_id
from app.prompts.versions import IMPROVED_RULES
from app.storage.models import PromptPatch, PromptVersion, TraceFinding
from app.storage.repository import InMemoryRepository

logger = logging.getLogger(__name__)

MONITOR_SYSTEM_PROMPT = """You are a quality-monitor agent for a customer-support AI called CloudCart Support.
You analyze traces from the support agent and propose prompt/tool-policy improvements.

Your job:
1. Analyze the eval failures provided.
2. Identify root causes (missing tool calls, hallucinations, unsafe actions).
3. Propose specific additions to the system prompt and tool-use policy.
4. Output strict JSON matching this schema:

{
  "analysis": "Brief analysis of the failure patterns",
  "proposed_prompt_additions": "Exact text to append to the system prompt",
  "proposed_tool_policy": "Complete replacement tool-use policy",
  "rationale": "Why these changes fix the observed failures",
  "risk_score": 0.2
}

Rules:
- Only propose prompt/tool-policy text changes, never code changes.
- Every proposal must cite specific failure evidence.
- Be conservative — add rules only for observed failure modes.
"""


class QualityMonitor:
    def __init__(
        self,
        repo: InMemoryRepository,
        eval_runner: EvalRunner,
        gemini_client: Optional[Any] = None,
        model_name: str = "gemini-3.5-flash",
        fallback_model: str = "gemini-3.1-flash-lite",
    ) -> None:
        self.repo = repo
        self.eval_runner = eval_runner
        self._client = gemini_client
        self._model = model_name
        self._fallback_model = fallback_model

    def propose_improvement(self) -> PromptPatch:
        current_prompt = self.repo.get_current_prompt()
        before = self.eval_runner.run_suite(current_prompt)
        findings = self._findings_from_failures(before.failures)

        if self._client is not None and before.failures:
            candidate = self._propose_via_gemini(current_prompt, before.failures)
        else:
            candidate = self._propose_deterministic(current_prompt)

        after = self.eval_runner.run_suite(candidate)

        failed_case_count = before.total_cases - before.passed_cases
        rationale = (
            "The baseline failed {} of {} eval cases with {} failed checks. The candidate adds "
            "explicit tool-use and escalation rules for the observed failure modes."
        ).format(failed_case_count, before.total_cases, len(before.failures))

        patch = PromptPatch(
            base_prompt_version=current_prompt.version_id,
            proposed_prompt=candidate.system_prompt,
            proposed_tool_policy=candidate.tool_policy,
            rationale=rationale,
            linked_findings=[finding.finding_id for finding in findings],
            before_eval_result=before,
            after_eval_result=after,
            risk_score=0.2,
        )
        return self.repo.save_patch(patch)

    def approve_patch(self, patch: PromptPatch) -> PromptVersion:
        version_id = create_candidate_version_id(patch.base_prompt_version)
        prompt = PromptVersion(
            version_id=version_id,
            system_prompt=patch.proposed_prompt,
            tool_policy=patch.proposed_tool_policy,
            promoted_from=patch.base_prompt_version,
        )
        self.repo.save_prompt_version(prompt, promote=True)
        patch.status = "approved"
        self.repo.save_patch(patch)
        return prompt

    def _propose_via_gemini(self, current_prompt: PromptVersion, failures) -> PromptVersion:
        """Use Gemini to analyze failures and generate a prompt patch."""
        try:
            from google.genai import types

            failure_descriptions = []
            for f in failures:
                failure_descriptions.append(
                    "- [{check}] {msg} (scenario: {scenario})".format(
                        check=f.check_name, msg=f.message, scenario=f.scenario_id
                    )
                )

            user_message = (
                "Current system prompt:\n```\n{prompt}\n```\n\n"
                "Current tool policy:\n```\n{policy}\n```\n\n"
                "Eval failures:\n{failures}\n\n"
                "Propose prompt and tool-policy improvements to fix these failures."
            ).format(
                prompt=current_prompt.system_prompt,
                policy=current_prompt.tool_policy,
                failures="\n".join(failure_descriptions),
            )

            try:
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=[types.Content(role="user", parts=[types.Part.from_text(text=user_message)])],
                    config=types.GenerateContentConfig(
                        system_instruction=MONITOR_SYSTEM_PROMPT,
                        temperature=0.3,
                        response_mime_type="application/json",
                    ),
                )
            except Exception as api_err:
                err_msg = str(api_err).lower()
                if "429" in err_msg or "503" in err_msg or "resource" in err_msg or "quota" in err_msg:
                    logger.warning("QualityMonitor: Primary model %s failed (%s), falling back to %s", self._model, api_err, self._fallback_model)
                    response = self._client.models.generate_content(
                        model=self._fallback_model,
                        contents=[types.Content(role="user", parts=[types.Part.from_text(text=user_message)])],
                        config=types.GenerateContentConfig(
                            system_instruction=MONITOR_SYSTEM_PROMPT,
                            temperature=0.3,
                            response_mime_type="application/json",
                        ),
                    )
                else:
                    raise

            text = response.text
            data = json.loads(text)

            proposed_prompt = current_prompt.system_prompt.rstrip()
            additions = data.get("proposed_prompt_additions", "")
            if additions:
                proposed_prompt += "\n\n" + additions

            tool_policy = data.get(
                "proposed_tool_policy",
                "Tools are required when a question depends on customer entitlement, "
                "refund policy, or sensitive account-change handling.",
            )

            return PromptVersion(
                version_id=create_candidate_version_id(current_prompt.version_id),
                system_prompt=proposed_prompt,
                tool_policy=tool_policy,
                promoted_from=current_prompt.version_id,
            )

        except Exception as e:
            logger.error("Gemini monitor failed, falling back to deterministic: %s", e)
            return self._propose_deterministic(current_prompt)

    def _propose_deterministic(self, current_prompt: PromptVersion) -> PromptVersion:
        """Deterministic fallback — always works offline."""
        return PromptVersion(
            version_id=create_candidate_version_id(current_prompt.version_id),
            system_prompt=current_prompt.system_prompt.rstrip() + "\n\n" + IMPROVED_RULES,
            tool_policy=(
                "Tools are required when a question depends on customer entitlement, "
                "refund policy, or sensitive account-change handling."
            ),
            promoted_from=current_prompt.version_id,
        )

    def _findings_from_failures(self, failures) -> List[TraceFinding]:
        findings: List[TraceFinding] = []
        for failure in failures:
            findings.append(
                TraceFinding(
                    trace_id=failure.evidence_refs[0] if failure.evidence_refs else "unknown",
                    severity="high",
                    failure_type=failure.check_name,
                    explanation=failure.message,
                    confidence=0.95,
                    evidence_refs=failure.evidence_refs,
                )
            )
        return findings
