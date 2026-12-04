"""CSV parsing, validation, and data-preparation service for SpendSense."""

from datetime import datetime
from io import BytesIO
from typing import Any
import pandas as pd
from sqlalchemy.orm import Session

from app.core.constants import (
    DUPLICATE_KEY_FIELDS,
    REQUIRED_CLAIM_COLUMNS,
    REQUIRED_POLICY_COLUMNS,
)
from app.database.repository import (
    claim_to_schema,
    get_all_claims,
    get_all_policy_rules,
    policy_rule_to_schema,
    replace_claims,
    replace_policy_rules,
)
from app.schemas.claim import ClaimItem, OverviewSummary, PolicyRuleItem

_REQUIRED_NON_EMPTY_CLAIM_FIELDS: tuple[str, ...] = (
    "employee_id",
    "employee_name",
    "department",
    "merchant",
    "payment_mode",
)


def _read_csv_dataframe(
    file_bytes: bytes,
    file_label: str,
    required_columns: tuple[str, ...],
) -> pd.DataFrame:
    """Decode CSV bytes into a DataFrame and validate required headers and rows."""
    if not file_bytes or not file_bytes.strip():
        raise ValueError(f"The uploaded {file_label} CSV file is empty.")

    try:
        df = pd.read_csv(
            BytesIO(file_bytes),
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except Exception as exc:
        raise ValueError(f"Could not read {file_label} as a valid CSV file.") from exc

    df.columns = [str(col).strip() for col in df.columns]
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        missing_str = ", ".join(missing_cols)
        raise ValueError(
            f"Missing required columns in {file_label} CSV: {missing_str}"
        )

    if df.empty:
        raise ValueError(f"The {file_label} CSV contains headers but no data rows.")

    return df


def _parse_non_negative_int(
    raw_value: str,
    field_name: str,
    row_number: int,
    file_label: str,
) -> int:
    """Parse a required whole-number field and reject negative or non-integer text."""
    cleaned = raw_value.strip()
    try:
        value = int(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"{file_label} row {row_number}: '{field_name}' must be a whole number (got '{cleaned}')."
        ) from exc

    if value < 0:
        raise ValueError(
            f"{file_label} row {row_number}: '{field_name}' cannot be negative (got {value})."
        )
    return value


def _extract_extra_data(
    row: dict[str, Any],
    standard_columns: tuple[str, ...],
) -> dict[str, Any]:
    """Collect any non-standard CSV columns into a JSON-safe dictionary."""
    standard_set = set(standard_columns)
    extra: dict[str, Any] = {}
    for col, raw_val in row.items():
        if col in standard_set:
            continue
        cleaned = str(raw_val).strip()
        extra[col] = cleaned if cleaned != "" else None
    return extra


def parse_and_validate_claims_csv(file_bytes: bytes) -> list[dict[str, Any]]:
    """Validate an uploaded expense_claims.csv and return clean claim dicts."""
    df = _read_csv_dataframe(file_bytes, "claims", REQUIRED_CLAIM_COLUMNS)
    records: list[dict[str, Any]] = []
    seen_claim_ids: set[str] = set()

    for idx, row in enumerate(df.to_dict(orient="records"), start=2):
        claim_id = str(row["claim_id"]).strip()
        if not claim_id:
            raise ValueError(f"claims row {idx}: 'claim_id' cannot be blank.")
        if claim_id in seen_claim_ids:
            raise ValueError(
                f"claims row {idx}: duplicate 'claim_id' '{claim_id}' found in file."
            )
        seen_claim_ids.add(claim_id)

        cleaned_fields: dict[str, str] = {}
        for field_name in _REQUIRED_NON_EMPTY_CLAIM_FIELDS:
            val = str(row[field_name]).strip()
            if not val:
                raise ValueError(
                    f"claims row {idx}: '{field_name}' cannot be blank."
                )
            cleaned_fields[field_name] = val

        claim_date = str(row["claim_date"]).strip()
        try:
            datetime.strptime(claim_date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(
                f"claims row {idx}: 'claim_date' must be YYYY-MM-DD (got '{claim_date}')."
            ) from exc

        amount_inr = _parse_non_negative_int(
            str(row["amount_inr"]),
            "amount_inr",
            idx,
            "claims",
        )

        raw_category = str(row["category"]).strip()
        category = raw_category if raw_category != "" else None
        description = str(row["description"]).strip()

        records.append(
            {
                "claim_id": claim_id,
                "employee_id": cleaned_fields["employee_id"],
                "employee_name": cleaned_fields["employee_name"],
                "department": cleaned_fields["department"],
                "claim_date": claim_date,
                "category": category,
                "merchant": cleaned_fields["merchant"],
                "description": description,
                "amount_inr": amount_inr,
                "payment_mode": cleaned_fields["payment_mode"],
                "extra_data": _extract_extra_data(row, REQUIRED_CLAIM_COLUMNS),
            }
        )

    return records


def parse_and_validate_policy_csv(file_bytes: bytes) -> list[dict[str, Any]]:
    """Validate an uploaded expense_policy.csv and return clean policy rule dicts."""
    df = _read_csv_dataframe(file_bytes, "policy", REQUIRED_POLICY_COLUMNS)
    records: list[dict[str, Any]] = []

    for idx, row in enumerate(df.to_dict(orient="records"), start=2):
        category = str(row["category"]).strip()
        rule = str(row["rule"]).strip()
        if not category:
            raise ValueError(f"policy row {idx}: 'category' cannot be blank.")
        if not rule:
            raise ValueError(f"policy row {idx}: 'rule' cannot be blank.")

        raw_limit = str(row["limit_inr"]).strip()
        limit_inr = (
            _parse_non_negative_int(raw_limit, "limit_inr", idx, "policy")
            if raw_limit != ""
            else None
        )

        records.append(
            {
                "category": category,
                "rule": rule,
                "limit_inr": limit_inr,
                "extra_data": _extract_extra_data(row, REQUIRED_POLICY_COLUMNS),
            }
        )

    return records


def count_duplicate_claims(claims: list[ClaimItem]) -> int:
    """Count duplicate claims matching employee_id, claim_date, merchant, and amount_inr."""
    if not claims:
        return 0
    seen_keys: set[tuple[Any, ...]] = set()
    duplicate_count = 0
    for claim in claims:
        key = tuple(getattr(claim, field) for field in DUPLICATE_KEY_FIELDS)
        if key in seen_keys:
            duplicate_count += 1
        else:
            seen_keys.add(key)
    return duplicate_count


def _collect_columns(
    base_columns: tuple[str, ...],
    items: list[ClaimItem] | list[PolicyRuleItem],
) -> list[str]:
    """Return standard columns plus any extra CSV column names present in stored items."""
    if not items:
        return []
    columns = list(base_columns)
    seen = set(columns)
    for item in items:
        for extra_key in item.extra_data:
            if extra_key not in seen:
                seen.add(extra_key)
                columns.append(extra_key)
    return columns


def get_overview_summary(db: Session) -> OverviewSummary:
    """Build overview counts, date range, and preview rows from SQLite."""
    claim_items = [claim_to_schema(row) for row in get_all_claims(db)]
    policy_items = [policy_rule_to_schema(row) for row in get_all_policy_rules(db)]

    dates = [claim.claim_date for claim in claim_items]
    missing_category_count = sum(
        1 for claim in claim_items if not claim.category or not claim.category.strip()
    )

    return OverviewSummary(
        total_claims=len(claim_items),
        total_amount_inr=sum(claim.amount_inr for claim in claim_items),
        start_date=min(dates) if dates else None,
        end_date=max(dates) if dates else None,
        missing_category_count=missing_category_count,
        duplicate_count=count_duplicate_claims(claim_items),
        policy_rule_count=len(policy_items),
        claims_columns=_collect_columns(REQUIRED_CLAIM_COLUMNS, claim_items),
        policy_columns=_collect_columns(REQUIRED_POLICY_COLUMNS, policy_items),
        preview_claims=claim_items,
        policy_rules=policy_items,
    )


def import_csv_data(
    db: Session,
    claims_bytes: bytes | None = None,
    policy_bytes: bytes | None = None,
) -> OverviewSummary:
    """Validate uploaded CSV files first, then overwrite only the uploaded tables."""
    if claims_bytes is None and policy_bytes is None:
        raise ValueError("Please provide at least one CSV file (claims or policy).")

    claim_records = (
        parse_and_validate_claims_csv(claims_bytes)
        if claims_bytes is not None
        else None
    )
    policy_records = (
        parse_and_validate_policy_csv(policy_bytes)
        if policy_bytes is not None
        else None
    )

    if claim_records is not None:
        replace_claims(db, claim_records)
    if policy_records is not None:
        replace_policy_rules(db, policy_records)

    return get_overview_summary(db)
