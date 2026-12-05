from dataclasses import replace
import json
from pathlib import Path
import unittest

from orchestrator.core import Model, OfflineProvider, Policy, ProviderUnavailable, Review, Task, run


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def fixture(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy.parse(fixture("policy.json"))
        self.task = Task.parse(fixture("release-note.json"))

    def test_standard_route_keeps_reviewer_independent(self):
        report = run(self.task, self.policy, OfflineProvider())
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["credits_used"], 5)
        self.assertEqual(report["draft"], list(self.task.facts))
        plan, draft, review = report["attempts"]
        self.assertEqual(plan["role"], "plan")
        self.assertNotEqual(draft["provider"], review["provider"])

    def test_japanese_careful_route(self):
        task = Task.parse(fixture("release-note.ja.json"))
        report = run(task, self.policy, OfflineProvider())
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["credits_used"], 7)
        self.assertEqual(report["attempts"][1]["model"], "local-draft-careful")

    def test_locale_blocks_ineligible_model(self):
        excluded = replace(self.policy.models[1], locales=("en",))
        policy = replace(self.policy, models=(self.policy.models[0], excluded, *self.policy.models[2:]))
        report = run(replace(self.task, locale="ja"), policy, OfflineProvider())
        self.assertEqual(report["attempts"][1]["model"], "local-draft-careful")

    def test_global_route_accounts_for_provider_conflict(self):
        models = (
            Model("plan-a", "a", ("plan",), ("en",), "standard", 1),
            Model("draft-a", "a", ("draft",), ("en",), "standard", 1),
            Model("draft-b", "b", ("draft",), ("en",), "standard", 2),
            Model("review-a", "a", ("review",), ("en",), "standard", 1),
            Model("review-b", "b", ("review",), ("en",), "standard", 8),
        )
        report = run(self.task, Policy(4, models), OfflineProvider())
        self.assertEqual(report["status"], "verified")
        self.assertEqual([a["model"] for a in report["attempts"]], ["plan-a", "draft-b", "review-a"])

    def test_status_is_blocked_before_spending_if_route_exceeds_budget(self):
        report = run(self.task, replace(self.policy, budget=4), OfflineProvider())
        self.assertEqual((report["status"], report["credits_used"]), ("blocked", 0))
        self.assertEqual(report["attempts"], [])

    def test_equal_provider_ids_block_before_spending(self):
        models = tuple(replace(model, provider="fixture-a") for model in self.policy.models)
        report = run(self.task, replace(self.policy, models=models), OfflineProvider())
        self.assertEqual((report["status"], report["credits_used"]), ("blocked", 0))

    def test_fallback_is_charged_and_review_remains_independent(self):
        report = run(self.task, self.policy, OfflineProvider("local-review"))
        self.assertEqual((report["status"], report["credits_used"]), ("verified", 8))
        self.assertEqual(report["attempts"][-2]["outcome"], "unavailable")
        self.assertEqual(report["attempts"][-1]["model"], "local-review-spare")
        self.assertNotEqual(report["attempts"][1]["provider"], report["attempts"][-1]["provider"])

    def test_fallback_is_skipped_when_remaining_budget_is_too_small(self):
        policy = replace(self.policy, budget=7)
        report = run(self.task, policy, OfflineProvider("local-review"))
        self.assertEqual((report["status"], report["credits_used"]), ("blocked", 5))
        self.assertEqual(report["attempts"][-1]["outcome"], "unavailable")

    def test_second_unavailability_exhausts_fallback(self):
        class UnavailableReview(OfflineProvider):
            def review(self, model, task, draft):
                raise ProviderUnavailable()

        report = run(self.task, self.policy, UnavailableReview())
        self.assertEqual(report["reason"], "fallback-exhausted")
        self.assertEqual(report["credits_used"], 8)

    def test_invalid_plan_does_not_reach_draft(self):
        class InvalidPlan(OfflineProvider):
            def plan(self, model, task):
                return (0, 0, 1)

        report = run(self.task, self.policy, InvalidPlan())
        self.assertEqual(report["reason"], "invalid-stage-output")
        self.assertEqual(len(report["attempts"]), 1)

    def test_reviewer_rejection_blocks_the_workflow(self):
        class RejectingReview(OfflineProvider):
            def review(self, model, task, draft):
                return Review(False, "Revise the draft.")

        report = run(self.task, self.policy, RejectingReview())
        self.assertEqual(report["reason"], "checks-failed")
        self.assertEqual(report["attempts"][-1]["outcome"], "rejected")

    def test_local_check_blocks_unverified_facts_even_when_reviewer_passes(self):
        class IncorrectDraft(OfflineProvider):
            def draft(self, model, task, order):
                return task.facts[:-1] + ("Unsupported fact.",)

            def review(self, model, task, draft):
                return Review(True, "Approved.")

        report = run(self.task, self.policy, IncorrectDraft())
        self.assertEqual(report["reason"], "checks-failed")
        self.assertEqual(len(report["attempts"]), 3)

    def test_local_check_rejects_a_draft_in_a_different_order_from_the_plan(self):
        class OrderedPlan(OfflineProvider):
            def plan(self, model, task):
                return (2, 0, 1)

        class PlanIgnored(OrderedPlan):
            def draft(self, model, task, order):
                return task.facts

        self.assertEqual(run(self.task, self.policy, OrderedPlan())["status"], "verified")
        self.assertEqual(run(self.task, self.policy, PlanIgnored())["reason"], "checks-failed")

    def test_duplicate_model_id_is_rejected(self):
        data = fixture("policy.json")
        data["models"].append(data["models"][0])
        with self.assertRaises(ValueError):
            Policy.parse(data)

    def test_boolean_budget_is_rejected(self):
        data = fixture("policy.json")
        data["budget"] = True
        with self.assertRaises(ValueError):
            Policy.parse(data)
