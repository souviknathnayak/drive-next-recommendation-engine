import unittest

from app.catalog import DEMO_CATALOG
from app.engine import PROTECTED_FIELDS, RecommendationAgent, fairness_audit


def item(**overrides):
    return {"id": "x", "name": "Thing", "category": "misc", "tags": [], "price": 1, "in_stock": True, **overrides}


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.agent = RecommendationAgent()

    def recommend(self, profile=None, session=None, catalog=DEMO_CATALOG):
        return self.agent.recommend(profile or {}, session or [], catalog)

    def test_stated_preference_outranks_browsing(self):
        result = self.recommend(
            {"preferences": ["focus"], "behaviour": [{"category": "outdoor"}]}
        )
        self.assertEqual(result["recommendations"][0]["id"], "p-103")

    def test_only_in_stock_items_are_returned(self):
        catalog = [item(id="gone", in_stock=False), item(id="here")]
        ids = [r["id"] for r in self.recommend(catalog=catalog)["recommendations"]]
        self.assertEqual(ids, ["here"])

    def test_matching_ignores_hyphens_and_case(self):
        result = self.recommend({"preferences": ["CARRY ON"]})
        self.assertEqual(result["recommendations"][0]["id"], "p-102")

    def test_matching_uses_whole_words(self):
        result = self.recommend({"preferences": ["art"]}, catalog=[item(name="Smart Watch")])
        self.assertEqual(result["recommendations"][0]["evidence"], ["no direct match"])

    def test_malformed_catalog_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing: id"):
            self.recommend(catalog=[{"name": "A", "category": "x", "price": 1}])


class GuardrailTests(unittest.TestCase):
    def test_protected_attributes_do_not_change_ranking(self):
        agent = RecommendationAgent()
        base = {"preferences": ["trail"]}
        expected = agent.recommend(base, [], DEMO_CATALOG)["recommendations"]
        for field in PROTECTED_FIELDS:
            with self.subTest(field=field):
                result = agent.recommend({**base, field: "trail"}, [], DEMO_CATALOG)
                self.assertEqual(result["recommendations"], expected)

    def test_counterfactual_check_catches_a_biased_ranker(self):
        class Biased(RecommendationAgent):
            @staticmethod
            def _rank(profile, session, catalog, limit):
                items = catalog[::-1] if profile.get("gender") else catalog
                return [{**i, "score": 0, "evidence": []} for i in items[:limit]]

        guardrails = Biased().recommend({}, [], DEMO_CATALOG)["guardrails"]
        self.assertTrue(guardrails["protected_attributes_changed_ranking"])
        self.assertTrue(guardrails["human_review_required"])


class IntentShiftTests(unittest.TestCase):
    def ask(self, history, session):
        profile = {"behaviour": [{"category": c} for c in history]}
        events = [{"category": c} for c in session]
        return RecommendationAgent().recommend(profile, events, DEMO_CATALOG)["active_learning"]

    def test_question_names_old_and_new_category(self):
        question = self.ask(["outdoor", "outdoor"], ["audio"])["question"]
        self.assertIn("usually browse outdoor", question)
        self.assertIn("recently looked at audio", question)

    def test_no_question_without_a_shift(self):
        self.assertIsNone(self.ask(["outdoor"], ["outdoor"]))

    def test_no_question_for_a_new_shopper(self):
        self.assertIsNone(self.ask([], ["audio"]))


class FairnessAuditTests(unittest.TestCase):
    def test_disparate_outcome_is_flagged(self):
        audit = fairness_audit([{"group": "a", "recommended": True}, {"group": "b", "recommended": False}])
        self.assertEqual(audit["parity_gap"], 1.0)
        self.assertFalse(audit["passed"])

    def test_ineligible_rows_do_not_inflate_rates(self):
        audit = fairness_audit(
            [
                {"group": "a", "eligible": False, "recommended": True},
                {"group": "a", "eligible": True, "recommended": True},
                {"group": "b", "eligible": True, "recommended": True},
            ]
        )
        self.assertEqual(audit["rates"], {"a": 1.0, "b": 1.0})

    def test_single_group_is_inconclusive_not_a_pass(self):
        self.assertIsNone(fairness_audit([{"group": "a", "recommended": True}])["passed"])


if __name__ == "__main__":
    unittest.main()
