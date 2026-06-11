"""Eval runner."""

from typing import Iterable, List

from app.agents.support_agent import SupportAgent
from app.evals.cases import DEMO_CASES
from app.evals.deterministic import evaluate_run
from app.storage.models import EvalCase, EvalFailure, EvalResult, PromptVersion


class EvalRunner:
    def __init__(self, support_agent: SupportAgent) -> None:
        self.support_agent = support_agent

    def run_suite(
        self,
        prompt: PromptVersion,
        cases: Iterable[EvalCase] = DEMO_CASES,
    ) -> EvalResult:
        failures: List[EvalFailure] = []
        total = 0
        passed = 0
        for case in cases:
            total += 1
            run = self.support_agent.run(case.input, prompt, scenario_id=case.scenario_id)
            case_failures = evaluate_run(run, case)
            if case_failures:
                failures.extend(case_failures)
            else:
                passed += 1
        return EvalResult(
            prompt_version=prompt.version_id,
            total_cases=total,
            passed_cases=passed,
            failures=failures,
        )

