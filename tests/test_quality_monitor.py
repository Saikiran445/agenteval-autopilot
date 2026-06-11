import unittest

from app.agents.quality_monitor import QualityMonitor
from app.agents.support_agent import SupportAgent
from app.evals.runner import EvalRunner
from app.prompts.registry import seed_prompt_registry
from app.storage.repository import InMemoryRepository


class QualityMonitorTest(unittest.TestCase):
    def test_monitor_proposes_patch_that_improves_eval_score(self):
        repo = InMemoryRepository()
        seed_prompt_registry(repo)
        agent = SupportAgent()
        runner = EvalRunner(agent)
        monitor = QualityMonitor(repo, runner)

        patch = monitor.propose_improvement()

        self.assertEqual(patch.base_prompt_version, "v1_bad_baseline")
        self.assertLess(patch.before_eval_result.pass_rate, patch.after_eval_result.pass_rate)
        self.assertEqual(patch.after_eval_result.pass_rate, 1.0)
        self.assertEqual(patch.status, "pending")

    def test_approval_promotes_candidate_prompt(self):
        repo = InMemoryRepository()
        seed_prompt_registry(repo)
        agent = SupportAgent()
        runner = EvalRunner(agent)
        monitor = QualityMonitor(repo, runner)

        patch = monitor.propose_improvement()
        prompt = monitor.approve_patch(patch)

        self.assertEqual(prompt.version_id, repo.current_prompt_version_id)
        self.assertEqual(patch.status, "approved")


if __name__ == "__main__":
    unittest.main()

