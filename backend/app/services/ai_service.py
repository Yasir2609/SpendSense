"""Centralised LLM integration service for SpendSense (Groq primary, Gemini backup)."""

import json
import re
from typing import Any

from app.core.config import settings
from app.core.constants import SUPPORTED_CATEGORIES
from app.models.claim import Claim, PolicyRule


class AIServiceError(Exception):
    """Safe, user-facing exception raised when LLM categorisation fails."""


def get_allowed_categories(
    claims: list[Claim],
    policy_rules: list[PolicyRule],
) -> list[str]:
    """Collect valid categories from policy rules, current claims, and defaults."""
    categories: list[str] = []
    seen: set[str] = set()

    def _add(cat: str | None) -> None:
        if not cat:
            return
        cleaned = cat.strip()
        if not cleaned or cleaned.lower() == "any" or cleaned in seen:
            return
        seen.add(cleaned)
        categories.append(cleaned)

    for rule in policy_rules:
        _add(rule.category)
    for claim in claims:
        _add(claim.category)
    for default_cat in SUPPORTED_CATEGORIES:
        _add(default_cat)

    return categories


def _build_categorisation_prompt(
    claims: list[Claim],
    allowed_categories: list[str],
) -> str:
    """Construct a strict JSON prompt using only merchant and description."""
    items = [
        {
            "claim_id": claim.claim_id,
            "merchant": claim.merchant,
            "description": claim.description or "",
        }
        for claim in claims
    ]
    categories_text = ", ".join(allowed_categories)
    return (
        "You are assisting a Finance Reviewer with expense categorisation.\n"
        "For each expense claim below, choose the single best category ONLY from this allowed list:\n"
        f"[{categories_text}]\n\n"
        "Rules:\n"
        "- Use only the allowed category names verbatim.\n"
        "- Return ONLY valid JSON with this exact shape:\n"
        '{"suggestions": [{"claim_id": "...", "suggested_category": "..."}]}\n\n'
        f"Claims:\n{json.dumps(items, ensure_ascii=False)}"
    )


def _call_groq(prompt: str, api_key: str, model: str) -> str:
    """Invoke Groq chat completions API with timeout and JSON output."""
    from groq import Groq

    client = Groq(api_key=api_key, timeout=float(settings.LLM_TIMEOUT_SECONDS))
    response = client.chat.completions.create(
        model=model or "qwen/qwen3.8-27b",
        messages=[
            {
                "role": "system",
                "content": "Respond with valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content if response.choices else ""
    if not content:
        raise AIServiceError("Groq returned an empty response.")
    return content


def _call_gemini(prompt: str, api_key: str, model: str) -> str:
    """Invoke Google Gemini API with timeout and JSON output."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options={"timeout": settings.LLM_TIMEOUT_SECONDS * 1000},
    )
    response = client.models.generate_content(
        model=model or "gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
        ),
    )
    content = getattr(response, "text", "") or ""
    if not content:
        raise AIServiceError("Gemini returned an empty response.")
    return content


def _invoke_provider(provider: str, api_key: str, model: str, prompt: str) -> str:
    """Dispatch a prompt to the configured LLM provider."""
    if not api_key:
        raise AIServiceError(f"API key is not configured for provider '{provider}'.")
    if provider == "groq":
        return _call_groq(prompt, api_key, model)
    if provider == "gemini":
        return _call_gemini(prompt, api_key, model)
    raise AIServiceError(f"Unsupported LLM provider '{provider}'.")


def _call_llm_with_fallback(prompt: str) -> tuple[str, str]:
    """Call primary LLM provider and fall back to backup provider if configured."""
    attempts: list[tuple[str, str, str]] = [
        (settings.LLM_PROVIDER, settings.LLM_API_KEY, settings.LLM_MODEL)
    ]
    if (
        settings.BACKUP_LLM_PROVIDER
        and settings.BACKUP_LLM_PROVIDER != settings.LLM_PROVIDER
        and settings.BACKUP_LLM_API_KEY
    ):
        attempts.append(
            (
                settings.BACKUP_LLM_PROVIDER,
                settings.BACKUP_LLM_API_KEY,
                settings.BACKUP_LLM_MODEL,
            )
        )

    errors: list[str] = []
    for provider, api_key, model in attempts:
        try:
            raw_text = _invoke_provider(provider, api_key, model, prompt)
            return raw_text, provider
        except AIServiceError as exc:
            errors.append(f"{provider}: {exc}")
        except Exception as exc:
            err_name = type(exc).__name__
            errors.append(f"{provider} request failed ({err_name})")

    raise AIServiceError(
        "AI categorisation could not be completed. " + " | ".join(errors)
    )


def _extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse JSON from raw LLM text, stripping optional think tags or code fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except ValueError as exc:
        raise AIServiceError("LLM returned invalid JSON output.") from exc

    if not isinstance(parsed, dict):
        raise AIServiceError("LLM JSON response must be an object.")
    return parsed


def _validate_suggestions(
    raw_text: str,
    claims: list[Claim],
    allowed_categories: list[str],
) -> list[dict[str, Any]]:
    """Validate LLM category suggestions against allowed categories."""
    payload = _extract_json_payload(raw_text)
    raw_items = payload.get("suggestions")
    if not isinstance(raw_items, list):
        raise AIServiceError("LLM response is missing a 'suggestions' list.")

    canonical_map = {cat.lower(): cat for cat in allowed_categories}
    by_claim_id: dict[str, str] = {}
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("claim_id", "")).strip()
        suggested = str(item.get("suggested_category", "")).strip()
        if cid:
            by_claim_id[cid] = suggested

    results: list[dict[str, Any]] = []
    for claim in claims:
        raw_cat = by_claim_id.get(claim.claim_id, "")
        canonical = canonical_map.get(raw_cat.lower())
        is_valid = canonical is not None
        results.append(
            {
                "claim_id": claim.claim_id,
                "employee_name": claim.employee_name,
                "claim_date": claim.claim_date,
                "merchant": claim.merchant,
                "description": claim.description or "",
                "amount_inr": claim.amount_inr,
                "suggested_category": canonical if is_valid else None,
                "is_valid": is_valid,
                "error": (
                    None
                    if is_valid
                    else f"Invalid or missing AI category suggestion ('{raw_cat}')."
                ),
            }
        )

    return results


def suggest_missing_categories(
    claims: list[Claim],
    allowed_categories: list[str],
) -> dict[str, Any]:
    """Suggest categories for missing-category claims without modifying DB state."""
    if not claims:
        return {
            "provider": None,
            "allowed_categories": allowed_categories,
            "suggestions": [],
        }

    prompt = _build_categorisation_prompt(claims, allowed_categories)
    raw_text, provider_used = _call_llm_with_fallback(prompt)
    validated = _validate_suggestions(raw_text, claims, allowed_categories)

    return {
        "provider": provider_used,
        "allowed_categories": allowed_categories,
        "suggestions": validated,
    }
