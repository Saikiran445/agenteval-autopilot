import unittest

from app.agents.support_agent import SupportAgent
from app.prompts.versions import BAD_BASELINE_PROMPT, BAD_BASELINE_TOOL_POLICY, IMPROVED_RULES
from app.storage.models import PromptVersion


class SupportAgentTest(unittest.TestCase):
    def test_improved_agent_calls_entitlement_tool(self):
        agent = SupportAgent()
        prompt = PromptVersion(
            version_id="v2_agent_improved",
            system_prompt=BAD_BASELINE_PROMPT + "\n" + IMPROVED_RULES,
            tool_policy="Tools are required.",
        )

        run = agent.run("Does customer C-104 have access to audit logs?", prompt)

        self.assertEqual(run.tool_calls[0].name, "check_feature_entitlement")
        self.assertIn("does not have audit logs", run.response.lower())


if __name__ == "__main__":
    unittest.main()

