"""Unit and API tests for Member 4: Policy Review module."""

import json
from pathlib import Path

from fastapi.responses import JSONResponse

from backend.app.api.routes import policy
from backend.app.schemas.review import ClaimRecord, ReviewActionRequest, ReviewStatus
from backend.app.services.duplicate_service import find_duplicate_groups
from backend.app.services.policy_service import (
    PolicyLimits,
    evaluate_all_claims,
    evaluate_single_claim,
    load_claims_from_csv,
    load_policy_rules,
)
from backend.app.services.review_service import ReviewService


def _make_claim(**overrides: object) -> ClaimRecord:
    base = {
        "claim_id": "CLM9001",
        "employee_id": "E101",
        "employee_name": "Aarav Sharma",
        "department": "Sales",
        "claim_date": "2026-10-01",
        "category": "Meals",
        "merchant": "Swiggy",
        "description": "Team lunch",
        "amount_inr": 1000,
        "payment_mode": "UPI",
    }
    base.update(overrides)
    return ClaimRecord(**base)


def test_policy_limit_boundaries() -> None:
    limits = PolicyLimits()

    assert evaluate_single_claim(_make_claim(category="Meals", amount_inr=1500), limits) == []
    meals_flags = evaluate_single_claim(_make_claim(category="Meals", amount_inr=1501), limits)
    assert [f.rule_code for f in meals_flags] == ["MEALS_LIMIT"]

    assert evaluate_single_claim(_make_claim(category="Travel - Local", amount_inr=3000), limits) == []
    travel_flags = evaluate_single_claim(
        _make_claim(category="Travel - Local", amount_inr=3001), limits
    )
    assert [f.rule_code for f in travel_flags] == ["LOCAL_TRAVEL_LIMIT"]

    assert (
        evaluate_single_claim(
            _make_claim(category="Hotel", description="Hotel stay - 2 nights", amount_inr=12000),
            limits,
        )
        == []
    )
    hotel_flags = evaluate_single_claim(
        _make_claim(category="Hotel", description="Hotel stay - 1 night", amount_inr=6500),
        limits,
    )
    assert [f.rule_code for f in hotel_flags] == ["HOTEL_LIMIT"]

    assert evaluate_single_claim(
        _make_claim(category="Client Entertainment", amount_inr=25000), limits
    ) == []
    hv_flags = evaluate_single_claim(
        _make_claim(category="Client Entertainment", amount_inr=25001), limits
    )
    assert [f.rule_code for f in hv_flags] == ["FINANCE_REVIEW"]


def test_strict_four_field_duplicate_detection_and_multi_flags() -> None:
    c1 = _make_claim(claim_id="CLM1", category="Meals", amount_inr=26000)
    c2 = _make_claim(claim_id="CLM2", category="Meals", amount_inr=26000)
    # Differing on any single field should NOT be treated as a duplicate
    diff_emp = _make_claim(claim_id="CLM3", employee_id="E102", amount_inr=26000)
    diff_date = _make_claim(claim_id="CLM4", claim_date="2026-10-02", amount_inr=26000)
    diff_merch = _make_claim(claim_id="CLM5", merchant="Zomato", amount_inr=26000)
    diff_amt = _make_claim(claim_id="CLM6", amount_inr=25999)

    dupes = find_duplicate_groups([c1, c2, diff_emp, diff_date, diff_merch, diff_amt])
    assert dupes == {"CLM1": ["CLM2"], "CLM2": ["CLM1"]}

    flags_map = evaluate_all_claims([c1, c2], PolicyLimits())
    codes = {f.rule_code for f in flags_map["CLM1"]}
    assert codes == {"MEALS_LIMIT", "FINANCE_REVIEW", "DUPLICATE"}


def test_dataset_policy_and_duplicates() -> None:
    rules, limits = load_policy_rules()
    claims = load_claims_from_csv()
    assert len(rules) == 5
    assert len(claims) == 156

    flags_map = evaluate_all_claims(claims, limits)
    flagged = {cid: flags for cid, flags in flags_map.items() if flags}
    dupes = [cid for cid, flags in flagged.items() if any(f.rule_code == "DUPLICATE" for f in flags)]
    high_val = [
        cid for cid, flags in flagged.items() if any(f.rule_code == "FINANCE_REVIEW" for f in flags)
    ]

    assert len(flagged) == 20
    assert len(dupes) == 8
    assert sorted(high_val) == ["CLM1151", "CLM1152"]


def test_api_routes_business_rules_and_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "test_spendsense.db"
    svc = ReviewService(database_url=f"sqlite:///{db_path.as_posix()}")
    policy._review_service = svc

    route_paths = {route.path for route in policy.router.routes}
    assert {
        "/api/v1/policy/rules",
        "/api/v1/policy/summary",
        "/api/v1/policy/flags",
        "/api/v1/policy/claims/{claim_id}",
        "/api/v1/claims/{claim_id}/approve",
        "/api/v1/claims/{claim_id}/reject",
        "/api/v1/claims/{claim_id}/reset",
        "/api/v1/policy/reset-all",
    }.issubset(route_paths)

    try:
        rules_resp = policy.get_policy_rules()
        assert rules_resp.success is True
        assert len(rules_resp.data) == 5

        summary_resp = policy.get_policy_summary()
        assert summary_resp.success is True
        assert summary_resp.data.pending_count == 20

        flags_resp = policy.get_policy_flags(status=None, rule_code=None)
        assert flags_resp.success is True
        assert len(flags_resp.data) == 20

        # Blocked actions must return 400/404 JSONResponse with success=False and clear message
        bad_reject = policy.reject_claim("CLM1134", ReviewActionRequest(comment="   "))
        assert isinstance(bad_reject, JSONResponse)
        assert bad_reject.status_code == 400
        assert json.loads(bad_reject.body)["success"] is False

        bad_dup_approve = policy.approve_claim("CLM1153", ReviewActionRequest(comment=""))
        assert isinstance(bad_dup_approve, JSONResponse)
        assert bad_dup_approve.status_code == 400
        assert json.loads(bad_dup_approve.body)["success"] is False

        bad_hv_approve = policy.approve_claim("CLM1151", ReviewActionRequest(comment=""))
        assert isinstance(bad_hv_approve, JSONResponse)
        assert bad_hv_approve.status_code == 400
        assert json.loads(bad_hv_approve.body)["success"] is False

        missing_claim = policy.get_claim_policy_detail("CLM_UNKNOWN")
        assert isinstance(missing_claim, JSONResponse)
        assert missing_claim.status_code == 404
        assert json.loads(missing_claim.body)["success"] is False

        # Valid decisions persist across a brand-new ReviewService instance
        ok_approve = policy.approve_claim(
            "CLM1134",
            ReviewActionRequest(comment="Team release dinner approved"),
        )
        assert ok_approve.success is True
        assert ok_approve.data.review.status == ReviewStatus.APPROVED

        ok_reject = policy.reject_claim(
            "CLM1153",
            ReviewActionRequest(comment="Duplicate of CLM1144"),
        )
        assert ok_reject.success is True
        assert ok_reject.data.review.status == ReviewStatus.REJECTED

        ok_reset = policy.reset_claim_review("CLM1134")
        assert ok_reset.success is True
        assert ok_reset.data.review.status == ReviewStatus.PENDING
        assert ok_reset.data.review.comment == ""

        # Re-approve CLM1134 to verify final counts on reload
        policy.approve_claim(
            "CLM1134",
            ReviewActionRequest(comment="Team release dinner approved"),
        )
    finally:
        svc.engine.dispose()

    reloaded = ReviewService(database_url=f"sqlite:///{db_path.as_posix()}")
    try:
        summary_after = reloaded.get_summary()
        assert summary_after.pending_count == 18
        assert summary_after.approved_count == 1
        assert summary_after.rejected_count == 1

        persisted = reloaded.get_claim_flags("CLM1153")
        assert persisted.review.status == ReviewStatus.REJECTED
        assert persisted.review.comment == "Duplicate of CLM1144"

        policy._review_service = reloaded
        reset_all_resp = policy.reset_all_claim_reviews()
        assert reset_all_resp.success is True
        assert reset_all_resp.data["reset_count"] == 2
        assert reloaded.get_summary().pending_count == 20
    finally:
        reloaded.engine.dispose()
