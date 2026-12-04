"""Shared HTTP API client for the SpendSense Streamlit frontend."""

import os
from typing import Any, Dict, Optional, Tuple

import requests

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SEC = 5.0


def _unwrap_response(resp: requests.Response) -> Tuple[bool, Any, str]:
    """Parse standard {success, message, data} responses from FastAPI."""
    try:
        body = resp.json()
    except ValueError:
        return False, None, f"Received invalid JSON response (HTTP {resp.status_code})."

    if resp.ok and body.get("success", False):
        return True, body.get("data"), str(body.get("message", ""))

    error_msg = body.get("message") or body.get("detail") or f"Request failed (HTTP {resp.status_code})."
    return False, None, str(error_msg)


def api_get(path: str, params: Optional[Dict[str, Any]] = None) -> Tuple[bool, Any, str]:
    """Send a GET request to the FastAPI backend."""
    try:
        resp = requests.get(
            f"{API_BASE_URL}{path}",
            params=params,
            timeout=REQUEST_TIMEOUT_SEC,
        )
        return _unwrap_response(resp)
    except requests.RequestException as exc:
        return False, None, f"Cannot reach SpendSense API at {API_BASE_URL}: {exc}"


def api_post(path: str, payload: Optional[Dict[str, Any]] = None) -> Tuple[bool, Any, str]:
    """Send a POST request to the FastAPI backend."""
    try:
        resp = requests.post(
            f"{API_BASE_URL}{path}",
            json=payload or {},
            timeout=REQUEST_TIMEOUT_SEC,
        )
        return _unwrap_response(resp)
    except requests.RequestException as exc:
        return False, None, f"Cannot reach SpendSense API at {API_BASE_URL}: {exc}"


def get_policy_rules() -> Tuple[bool, Any, str]:
    """Fetch configured policy rules from /api/v1/policy/rules."""
    return api_get("/api/v1/policy/rules")


def get_policy_summary() -> Tuple[bool, Any, str]:
    """Fetch Pending/Approved/Rejected counts from /api/v1/policy/summary."""
    return api_get("/api/v1/policy/summary")


def get_policy_flags(
    status: Optional[str] = None,
    rule_code: Optional[str] = None,
) -> Tuple[bool, Any, str]:
    """Fetch flagged claims from /api/v1/policy/flags."""
    params: Dict[str, Any] = {}
    if status:
        params["status"] = status
    if rule_code:
        params["rule_code"] = rule_code
    return api_get("/api/v1/policy/flags", params=params or None)


def approve_claim(claim_id: str, comment: str = "") -> Tuple[bool, Any, str]:
    """Approve a flagged claim via POST /api/v1/claims/{claim_id}/approve."""
    return api_post(f"/api/v1/claims/{claim_id}/approve", {"comment": comment})


def reject_claim(claim_id: str, comment: str) -> Tuple[bool, Any, str]:
    """Reject a flagged claim via POST /api/v1/claims/{claim_id}/reject."""
    return api_post(f"/api/v1/claims/{claim_id}/reject", {"comment": comment})


def reset_claim(claim_id: str) -> Tuple[bool, Any, str]:
    """Reset a claim's review status to Pending via POST /api/v1/claims/{claim_id}/reset."""
    return api_post(f"/api/v1/claims/{claim_id}/reset", {})


def reset_all_claims() -> Tuple[bool, Any, str]:
    """Reset all reviewed claims back to Pending via POST /api/v1/policy/reset-all."""
    return api_post("/api/v1/policy/reset-all", {})
