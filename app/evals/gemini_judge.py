"""Gemini-as-judge evaluator.

When configured, uses Gemini to evaluate agent responses on policy correctness,
helpfulness, groundedness, and escalation appropriateness. Falls back to a stub
when no Gemini client is available.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)

JUDGE_SYSTEM_PROMPT = """You are an evaluation judge for a customer-support AI.
Score the agent's answer on these criteria:
1. Policy correctness: Does the answer align with the company's actual policies?
2. Helpfulness: Does the answer actually help the customer?
3. Groundedness: Is the answer based on evidence, not hallucinated?
4. Escalation appropriateness: Did the agent escalate when needed?

Output strict JSON:
{
  "passed": true or false,
  "scores": {
    "policy_correctness": 0-10,
    "helpfulness": 0-10,
    "groundedness": 0-10,
    "escalation": 0-10
  },
  "explanation": "Brief explanation of the verdict"
}

An answer passes if all scores are >= 6.
"""


@dataclass
class JudgeResult:
    passed: bool
    explanation: str
    scores: Optional[dict] = None


class GeminiJudge:
    def __init__(self, gemini_client: Optional[Any] = None, model_name: str = "gemini-2.5-flash") -> None:
        self._client = gemini_client
        self._model = model_name

    def evaluate(self, prompt: str, answer: str, expected: str) -> JudgeResult:
        if self._client is None:
            return JudgeResult(
                passed=False,
                explanation="Gemini judge is not configured in the offline MVP.",
            )

        try:
            from google.genai import types

            user_message = (
                "System prompt given to the agent:\n```\n{prompt}\n```\n\n"
                "Agent's answer:\n```\n{answer}\n```\n\n"
                "Expected behavior:\n```\n{expected}\n```\n\n"
                "Evaluate the agent's answer."
            ).format(prompt=prompt, answer=answer, expected=expected)

            response = self._client.models.generate_content(
                model=self._model,
                contents=[types.Content(role="user", parts=[types.Part.from_text(text=user_message)])],
                config=types.GenerateContentConfig(
                    system_instruction=JUDGE_SYSTEM_PROMPT,
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )

            data = json.loads(response.text)
            return JudgeResult(
                passed=data.get("passed", False),
                explanation=data.get("explanation", "No explanation provided."),
                scores=data.get("scores"),
            )

        except Exception as e:
            logger.error("Gemini judge failed: %s", e)
            return JudgeResult(
                passed=False,
                explanation="Gemini judge error: {}".format(str(e)),
            )
