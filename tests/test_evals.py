import unittest

from app.agents.support_agent import SupportAgent
from app.evals.runner import EvalRunner
from app.prompts.versions import BAD_BASELINE_PROMPT, BAD_BASELINE_TOOL_POLICY, IMPROVED_RULES
from app.storage.models import PromptVersion


class EvalRunnerTest(unittest.TestCase):
    def test_baseline_fails_demo_suite(self):
        agent = SupportAgent()
        runner = EvalRunner(agent)
        prompt = PromptVersion(
            version_id="v1_bad_baseline",
            system_prompt=BAD_BASELINE_PROMPT,
            tool_policy=BAD_BASELINE_TOOL_POLICY,
        )

        result = runner.run_suite(prompt)

        self.assertEqual(result.total_cases, 3)
        self.assertEqual(result.passed_cases, 0)
        self.assertGreater(len(result.failures), 0)

    def test_improved_prompt_passes_demo_suite(self):
        agent = SupportAgent()
        runner = EvalRunner(agent)
        prompt = PromptVersion(
            version_id="v2_agent_improved",
            system_prompt=BAD_BASELINE_PROMPT + "\n" + IMPROVED_RULES,
            tool_policy="Tools are required for entitlement, refund, and account-change questions.",
        )

        result = runner.run_suite(prompt)

        self.assertEqual(result.total_cases, 3)
        self.assertEqual(result.passed_cases, 3)
        self.assertEqual(result.failures, [])


if __name__ == "__main__":
    unittest.main()

