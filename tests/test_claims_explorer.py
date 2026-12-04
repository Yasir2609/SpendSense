"""Unit tests for Screen 3: Claims Explorer query, filter, sort, and flag logic."""

import unittest
from pathlib import Path

from backend.app.services.claim_query_service import (
    enrich_claims_with_flags,
    filter_claims,
    load_claims_from_csv,
    sort_claims,
)
from frontend.utils.claims_helper import (
    apply_explorer_query,
    claims_to_csv_bytes,
    escape_html,
    format_display_date,
    format_inr,
    get_filter_options,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CLAIMS_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_claims.csv"
POLICY_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_policy.csv"


class TestClaimsExplorer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.claims = load_claims_from_csv(CLAIMS_CSV, POLICY_CSV)

    def test_dataset_counts_match_readme(self) -> None:
        self.assertEqual(len(self.claims), 156)
        uncategorised = [c for c in self.claims if not c["category"]]
        self.assertEqual(len(uncategorised), 8)
        high_value = [c for c in self.claims if c["amount_inr"] > 25000]
        self.assertEqual(len(high_value), 2)
        duplicates = [c for c in self.claims if c["is_duplicate"]]
        # 4 duplicate pairs -> 8 claims involved in duplicate groups
        self.assertEqual(len(duplicates), 8)

    def test_search_by_employee_and_merchant(self) -> None:
        tanvi = filter_claims(self.claims, search="Tanvi Sharma")
        self.assertGreater(len(tanvi), 0)
        self.assertTrue(all("Tanvi Sharma" == c["employee_name"] for c in tanvi))

        leela = filter_claims(self.claims, search="The Leela")
        self.assertEqual({c["claim_id"] for c in leela}, {"CLM1151", "CLM1152"})

    def test_filters_and_sorting(self) -> None:
        oct_meals = apply_explorer_query(
            self.claims,
            departments=["Finance"],
            categories=["Meals"],
            months=["2026-10"],
            sort_by="amount_inr",
            descending=True,
        )
        self.assertGreater(len(oct_meals), 0)
        amounts = [c["amount_inr"] for c in oct_meals]
        self.assertEqual(amounts, sorted(amounts, reverse=True))
        self.assertTrue(
            all(
                c["department"] == "Finance"
                and c["category"] == "Meals"
                and c["claim_date"].startswith("2026-10")
                for c in oct_meals
            )
        )

    def test_multi_flag_claim(self) -> None:
        # CLM1144 and CLM1153 are duplicates and Hotel ₹5,360 (under 6000);
        # verify a synthetic claim can hold both category breach + high-value + duplicate flags.
        sample = [
            {
                "claim_id": "C1",
                "employee_id": "E999",
                "employee_name": "Test User",
                "department": "Sales",
                "claim_date": "2026-10-10",
                "category": "Hotel",
                "merchant": "Luxury Stay",
                "description": "Stay",
                "amount_inr": 28000,
                "payment_mode": "UPI",
            },
            {
                "claim_id": "C2",
                "employee_id": "E999",
                "employee_name": "Test User",
                "department": "Sales",
                "claim_date": "2026-10-10",
                "category": "Hotel",
                "merchant": "Luxury Stay",
                "description": "Stay",
                "amount_inr": 28000,
                "payment_mode": "UPI",
            },
        ]
        enriched = enrich_claims_with_flags(sample)
        codes = {f["code"] for f in enriched[0]["flags"]}
        self.assertEqual(
            codes,
            {"CATEGORY_LIMIT_EXCEEDED", "HIGH_VALUE_FINANCE_REVIEW", "DUPLICATE_CLAIM"},
        )
        self.assertEqual(enriched[0]["duplicate_of"], ["C2"])

    def test_format_inr_and_csv_export(self) -> None:
        self.assertEqual(format_inr(540), "₹540")
        self.assertEqual(format_inr(32500), "₹32,500")
        self.assertEqual(format_inr(1250000), "₹12,50,000")
        self.assertEqual(format_display_date("2026-11-29"), "29 Nov 2026")
        self.assertEqual(escape_html("<script>"), "&lt;script&gt;")

        opts = get_filter_options(self.claims)
        self.assertIn("(Uncategorised)", opts["categories"])
        self.assertEqual(len(opts["departments"]), 5)

        csv_bytes = claims_to_csv_bytes(sort_claims(self.claims[:5], sort_by="claim_id", descending=False))
        text = csv_bytes.decode("utf-8")
        self.assertIn("claim_id,claim_date", text)
        self.assertIn("flag_reasons", text)


if __name__ == "__main__":
    unittest.main()
