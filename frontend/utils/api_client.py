"""Centralised HTTP client for communicating with the SpendSense FastAPI backend."""

import os
from pathlib import Path
from typing import Any
from dotenv import load_dotenv
import requests

_ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT_DIR / ".env")

API_BASE_URL: str = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
API_V1_URL: str = f"{API_BASE_URL}/api/v1"
DEFAULT_TIMEOUT_SECONDS: int = 30
AI_TIMEOUT_SECONDS: int = 60


class APIClientError(RuntimeError):
    """Raised when a SpendSense API request fails."""


class APIClient:
    """Typed client for the dashboard APIs backed by the shared SQLite database."""

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            with requests.Session() as session:
                if "127.0.0.1" in self.base_url or "localhost" in self.base_url:
                    session.trust_env = False
                response = session.get(
                    f"{self.base_url}/api/v1{path}",
                    params=params,
                    timeout=DEFAULT_TIMEOUT_SECONDS,
                )
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise APIClientError(f"Could not contact SpendSense backend: {exc}") from exc
        if not response.ok or not isinstance(payload, dict) or not payload.get("success"):
            message = payload.get("message") if isinstance(payload, dict) else None
            raise APIClientError(str(message or f"Request failed (HTTP {response.status_code})."))
        return payload.get("data")

    def get_dashboard_summary(self, department: str | None = None, month: str | None = None) -> dict[str, Any]:
        return self._get("/dashboard/summary", {"department": department, "month": month}) or {}

    def get_category_breakdown(self, department: str | None = None, month: str | None = None) -> list[dict[str, Any]]:
        return self._get("/dashboard/category", {"department": department, "month": month}) or []

    def get_department_breakdown(self, department: str | None = None, month: str | None = None) -> list[dict[str, Any]]:
        return self._get("/dashboard/department", {"department": department, "month": month}) or []

    def get_monthly_trend(self, department: str | None = None, month: str | None = None) -> list[dict[str, Any]]:
        return self._get("/dashboard/monthly", {"department": department, "month": month}) or []


def get_api_client() -> APIClient:
    return APIClient()


def _policy_request(method: str, path: str, **kwargs: Any) -> tuple[bool, Any, str]:
    result = _request(method, path, **kwargs)
    if result.get("success"):
        return True, (result.get("data") or {}), str(result.get("message") or "Request completed")
    return False, result.get("data"), str(result.get("message") or "Request failed")


def get_policy_summary() -> tuple[bool, dict[str, Any], str]:
    return _policy_request("GET", "/policy/summary")


def get_policy_flags() -> tuple[bool, list[dict[str, Any]], str]:
    ok, data, message = _policy_request("GET", "/policy/flags")
    return ok, data if isinstance(data, list) else [], message


def get_policy_rules() -> tuple[bool, list[dict[str, Any]], str]:
    ok, data, message = _policy_request("GET", "/policy/rules")
    return ok, data if isinstance(data, list) else [], message


def _review_action(path: str, comment: str | None = None) -> tuple[bool, Any, str]:
    return _policy_request("POST", path, json={"comment": comment or ""} if comment is not None else {})


def approve_claim(claim_id: str, comment: str = "") -> tuple[bool, Any, str]:
    return _review_action(f"/claims/{claim_id}/approve", comment)


def reject_claim(claim_id: str, comment: str = "") -> tuple[bool, Any, str]:
    return _review_action(f"/claims/{claim_id}/reject", comment)


def reset_claim(claim_id: str) -> tuple[bool, Any, str]:
    return _review_action(f"/claims/{claim_id}/reset")


def reset_all_claims() -> tuple[bool, Any, str]:
    return _review_action("/policy/reset-all")


def ask_question(question: str) -> dict[str, Any]:
    return _request("POST", "/ask", json={"question": question}, timeout=AI_TIMEOUT_SECONDS)


def _error_response(message: str) -> dict[str, Any]:
    """Return a standard error dictionary matching the backend envelope."""
    return {
        "success": False,
        "message": message,
        "data": {},
    }


def _handle_response(response: requests.Response) -> dict[str, Any]:
    """Parse a JSON API response and normalize error messages."""
    try:
        payload = response.json()
    except ValueError:
        return _error_response(
            f"Backend returned an invalid response (HTTP {response.status_code})."
        )

    if isinstance(payload, dict) and "success" in payload:
        return payload

    if response.ok:
        return {
            "success": True,
            "message": "Request completed",
            "data": payload,
        }

    detail = payload.get("detail") if isinstance(payload, dict) else None
    return _error_response(str(detail or f"Request failed (HTTP {response.status_code})."))


def _get_http_session() -> requests.Session:
    """Create a requests Session; bypass system proxies for local FastAPI URLs."""
    session = requests.Session()
    if "127.0.0.1" in API_BASE_URL or "localhost" in API_BASE_URL:
        session.trust_env = False
    return session


def _request(
    method: str,
    path: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    **kwargs: Any,
) -> dict[str, Any]:
    """Execute an HTTP request against the FastAPI backend safely."""
    url = f"{API_V1_URL}{path}"
    try:
        with _get_http_session() as session:
            response = session.request(method, url, timeout=timeout, **kwargs)
        return _handle_response(response)
    except requests.ConnectionError:
        return _error_response(
            f"Cannot connect to SpendSense backend at {API_BASE_URL}. Make sure FastAPI is running."
        )
    except requests.Timeout:
        return _error_response(
            "Request timed out while waiting for the SpendSense backend."
        )
    except requests.RequestException as exc:
        return _error_response(f"Network error while contacting backend: {exc}")


def get_overview() -> dict[str, Any]:
    """Fetch persisted overview counts and preview claims from the backend."""
    return _request("GET", "/upload/overview")


def upload_csv_files(
    claims_file: Any = None,
    policy_file: Any = None,
) -> dict[str, Any]:
    """Upload claims and/or policy CSV files to the backend import endpoint."""
    files: dict[str, tuple[str, bytes, str]] = {}
    if claims_file is not None:
        files["claims_file"] = (
            claims_file.name,
            claims_file.getvalue(),
            "text/csv",
        )
    if policy_file is not None:
        files["policy_file"] = (
            policy_file.name,
            policy_file.getvalue(),
            "text/csv",
        )
    return _request("POST", "/upload", files=files)


def load_sample_dataset() -> dict[str, Any]:
    """Ask the backend to load the bundled P1_SpendSense_Data sample CSVs."""
    return _request("POST", "/upload/sample")


def categorise_missing_claims() -> dict[str, Any]:
    """Request AI category suggestions for claims with missing categories."""
    return _request("POST", "/ai/categorise", timeout=AI_TIMEOUT_SECONDS)


def save_claim_category(claim_id: str, category: str) -> dict[str, Any]:
    """Persist a reviewer-approved or edited category for a single claim."""
    return _request(
        "POST",
        f"/claims/{claim_id}/category",
        json={"category": category},
    )
