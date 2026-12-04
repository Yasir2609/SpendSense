"""Unit tests for Screen 3: Claims Explorer query, filter, sort, flag, and DB integration logic."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from backend.app.services.claim_query_service import (
    enrich_claims_with_flags,
    filter_claims,
    load_claims_from_csv,
    load_claims_from_sqlite_or_csv,
    sort_claims,
)
from frontend.utils.claims_helper import (
    _overlay_policy_reviews_from_api,
    apply_explorer_query,
    claims_to_csv_bytes,
    escape_html,
    format_display_date,
    format_inr,
    get_filter_options,
    load_claims_data,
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
        self.assertEqual(len(duplicates), 8)

    def test_search_by_employee_and_merchant(self) -> None:
        tanvi = filter_claims(self.claims, search="Tanvi Sharma")
        self.assertGreater(len(tanvi), 0)
        self.assertTrue(all(c["employee_name"] == "Tanvi Sharma" for c in tanvi))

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

    def test_multi_flag_claim_and_teammate_codes(self) -> None:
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

        # Member 4 Policy Review uses 'DUPLICATE' / 'FINANCE_REVIEW' codes
        m4_claim = [
            {
                "claim_id": "C3",
                "employee_id": "E100",
                "employee_name": "A",
                "department": "HR",
                "claim_date": "2026-10-10",
                "category": "Meals",
                "merchant": "Swiggy",
                "description": "Lunch",
                "amount_inr": 500,
                "payment_mode": "UPI",
                "flags": [{"code": "DUPLICATE", "reason": "Dup", "severity": "high"}],
                "is_duplicate": True,
            }
        ]
        self.assertEqual(len(filter_claims(m4_claim, flag_filter="Duplicates Only")), 1)
        self.assertEqual(len(filter_claims(m4_claim, flag_filter="Policy Limit Breaches Only")), 0)

        # 2-night hotel stay at ₹10,000 (₹5,000/night) should NOT exceed ₹6,000/night limit
        two_night_hotel = enrich_claims_with_flags(
            [
                {
                    "claim_id": "H2",
                    "employee_id": "E107",
                    "employee_name": "Arjun Patil",
                    "department": "Engineering",
                    "claim_date": "2026-10-01",
                    "category": "Hotel",
                    "merchant": "Taj Hotels",
                    "description": "Hotel stay Mumbai - 2 nights",
                    "amount_inr": 10000,
                    "payment_mode": "UPI",
                }
            ]
        )
        self.assertFalse(two_night_hotel[0]["is_flagged"])

    def test_overlay_policy_flags_api_response(self) -> None:
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "success": True,
            "data": [
                {
                    "claim": {"claim_id": "CLM1151"},
                    "flags": [
                        {
                            "rule_code": "FINANCE_REVIEW",
                            "category": "Any",
                            "reason": "Exceeds ₹25,000",
                            "severity": "high",
                        }
                    ],
                    "review": {
                        "claim_id": "CLM1151",
                        "status": "Approved",
                        "comment": "VP approved",
                    },
                }
            ],
        }
        with patch("frontend.utils.claims_helper.requests.get", return_value=mock_resp) as mock_get:
            updated, synced = _overlay_policy_reviews_from_api(self.claims, "http://127.0.0.1:8000")
            mock_get.assert_called_once_with("http://127.0.0.1:8000/api/v1/policy/flags", timeout=1.5)
        self.assertTrue(synced)
        target = next(c for c in updated if c["claim_id"] == "CLM1151")
        self.assertEqual(target["review_status"], "Approved")
        self.assertEqual(target["review_comment"], "VP approved")
        self.assertEqual(target["flags"][0]["rule_code"], "FINANCE_REVIEW")

    def test_load_claims_data_always_overlays_policy_flags_over_claims_api(self) -> None:
        claims_api_resp = Mock()
        claims_api_resp.status_code = 200
        claims_api_resp.json.return_value = {
            "claims": [
                {
                    "claim_id": "CLM1151",
                    "employee_id": "E103",
                    "employee_name": "Rohan Reddy",
                    "department": "Finance",
                    "claim_date": "2026-10-21",
                    "category": "Client Entertainment",
                    "merchant": "The Leela",
                    "description": "Client dinner",
                    "amount_inr": 32500,
                    "payment_mode": "Personal Card",
                    "review_status": "Pending",
                    "review_comment": "",
                }
            ]
        }
        policy_api_resp = Mock()
        policy_api_resp.status_code = 200
        policy_api_resp.json.return_value = {
            "success": True,
            "data": [
                {
                    "claim": {"claim_id": "CLM1151"},
                    "flags": [
                        {
                            "rule_code": "FINANCE_REVIEW",
                            "category": "Any",
                            "reason": "Exceeds ₹25,000",
                            "severity": "high",
                        }
                    ],
                    "review": {
                        "claim_id": "CLM1151",
                        "status": "Rejected",
                        "comment": "Missing leadership sign-off",
                    },
                }
            ],
        }

        def _fake_get(url: str, timeout: float = 1.5, **kwargs):
            if url.endswith("/api/v1/claims"):
                return claims_api_resp
            if url.endswith("/api/v1/policy/flags"):
                return policy_api_resp
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("frontend.utils.claims_helper.requests.get", side_effect=_fake_get):
            loaded, source = load_claims_data("http://127.0.0.1:8000")

        self.assertIn("Live Backend API", source)
        self.assertEqual(loaded[0]["review_status"], "Rejected")
        self.assertEqual(loaded[0]["review_comment"], "Missing leadership sign-off")
        self.assertEqual(loaded[0]["flags"][0]["code"], "FINANCE_REVIEW")

        opts = get_filter_options(loaded)
        self.assertEqual(opts["review_statuses"], ["Approved", "Pending", "Rejected"])

    def test_sqlite_integration_with_yasir_and_adithya_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "spendsense.db"
            conn = sqlite3.connect(str(db_path))
            conn.execute(
                """
                CREATE TABLE claims (
                    claim_id TEXT PRIMARY KEY,
                    employee_id TEXT,
                    employee_name TEXT,
                    department TEXT,
                    claim_date TEXT,
                    category TEXT,
                    merchant TEXT,
                    description TEXT,
                    amount_inr INTEGER,
                    payment_mode TEXT,
                    ai_suggested_category TEXT,
                    is_duplicate INTEGER,
                    duplicate_of TEXT,
                    policy_flags TEXT,
                    review_status TEXT,
                    reviewer_comment TEXT
                )
                """
            )
            conn.execute(
                """
                INSERT INTO claims VALUES (
                    'CLM9001', 'E101', 'Aarav Sharma', 'Sales', '2026-10-15',
                    'Meals', 'Zomato', 'Working lunch', 1800, 'UPI',
                    'Meals', 0, NULL, ?, 'Pending', ''
                )
                """,
                (json.dumps([]),),
            )
            conn.execute(
                "CREATE TABLE policy_reviews (claim_id TEXT PRIMARY KEY, status TEXT, comment TEXT, updated_at TEXT)"
            )
            conn.execute(
                "INSERT INTO policy_reviews VALUES ('CLM9001', 'Approved', 'Pre-approved client lunch', '2026-12-04T12:00:00Z')"
            )
            conn.commit()
            conn.close()

            loaded, source = load_claims_from_sqlite_or_csv(db_path, CLAIMS_CSV, POLICY_CSV)
            self.assertIn("spendsense.db", source)
            self.assertEqual(len(loaded), 1)
            row = loaded[0]
            self.assertEqual(row["claim_id"], "CLM9001")
            self.assertTrue(row["ai_categorised"])
            self.assertEqual(row["suggested_category"], "Meals")
            self.assertEqual(row["review_status"], "Approved")
            self.assertEqual(row["review_comment"], "Pre-approved client lunch")
            self.assertTrue(row["is_flagged"])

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
