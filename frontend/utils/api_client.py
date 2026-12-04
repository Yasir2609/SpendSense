"""Shared HTTP API client for the SpendSense Streamlit frontend."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

import requests
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
API_PREFIX = "/api/v1"
REQUEST_TIMEOUT_SEC = 5.0
DEFAULT_TIMEOUT_SECONDS = 15


class APIClientError(Exception):
    """Raised when a backend API request fails or returns an error payload."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        detail: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail


class SpendSenseAPIClient:
    """HTTP client encapsulating SpendSense FastAPI endpoint calls."""

    def __init__(self, base_url: Optional[str] = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> None:
        raw_base = (base_url or os.getenv("API_BASE_URL") or API_BASE_URL).strip()
        self.base_url = raw_base.rstrip("/")
        self.api_url = f"{self.base_url}{API_PREFIX}"
        self.timeout = timeout
        self._session = requests.Session()

    def _build_url(self, endpoint: str) -> str:
        clean_endpoint = endpoint if endpoint.startswith("/") else f"/{endpoint}"
        return f"{self.api_url}{clean_endpoint}"

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        timeout: Optional[int] = None,
    ) -> Any:
        """Execute an HTTP request and unwrap the standard SpendSense JSON envelope."""
        url = self._build_url(endpoint)
        clean_params = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        request_timeout = timeout or self.timeout

        try:
            response = self._session.request(
                method=method.upper(),
                url=url,
                params=clean_params or None,
                json=json_body,
                timeout=request_timeout,
            )
        except requests.exceptions.ConnectionError as exc:
            raise APIClientError(
                "Unable to connect to the SpendSense backend API. "
                f"Ensure FastAPI is running at {self.base_url}.",
                detail=str(exc),
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise APIClientError(
                "The backend request timed out. Please try again.",
                detail=str(exc),
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise APIClientError(
                "Network error while communicating with the SpendSense backend.",
                detail=str(exc),
            ) from exc

        return self._parse_response(response)

    @staticmethod
    def _parse_response(response: requests.Response) -> Any:
        """Validate HTTP status and standard {success, message, data} envelope."""
        try:
            payload = response.json()
        except ValueError as exc:
            if response.ok:
                return response.text
            raise APIClientError(
                f"Backend returned an invalid response (HTTP {response.status_code}).",
                status_code=response.status_code,
            ) from exc

        if not response.ok:
            error_message = (
                payload.get("message")
                or payload.get("detail")
                or f"Backend request failed with HTTP {response.status_code}."
            )
            if isinstance(error_message, list):
                error_message = "; ".join(str(item.get("msg", item)) for item in error_message)
            raise APIClientError(str(error_message), status_code=response.status_code)

        if isinstance(payload, dict) and "success" in payload:
            if not payload.get("success", False):
                raise APIClientError(
                    str(payload.get("message") or "Operation failed."),
                    status_code=response.status_code,
                )
            return payload.get("data")

        return payload

    def get_dashboard_summary(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> dict[str, Any]:
        """Fetch overall KPI summary, filter options, and top employees."""
        data = self._request(
            "GET",
            "/dashboard/summary",
            params={"department": department, "month": month},
        )
        return data if isinstance(data, dict) else {}

    def get_category_breakdown(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Fetch spend aggregated by expense category."""
        data = self._request(
            "GET",
            "/dashboard/category",
            params={"department": department, "month": month},
        )
        return data if isinstance(data, list) else []

    def get_department_breakdown(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Fetch spend aggregated by department."""
        data = self._request(
            "GET",
            "/dashboard/department",
            params={"department": department, "month": month},
        )
        return data if isinstance(data, list) else []

    def get_monthly_trend(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Fetch monthly spend trend data."""
        data = self._request(
            "GET",
            "/dashboard/monthly",
            params={"department": department, "month": month},
        )
        return data if isinstance(data, list) else []


_client_instance: Optional[SpendSenseAPIClient] = None


def get_api_client() -> SpendSenseAPIClient:
    """Return a shared SpendSenseAPIClient instance."""
    global _client_instance
    if _client_instance is None:
        _client_instance = SpendSenseAPIClient()
    return _client_instance


# --- Member 4: Policy Review procedural helpers (preserved for compatibility) ---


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
