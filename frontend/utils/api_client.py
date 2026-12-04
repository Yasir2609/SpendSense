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
