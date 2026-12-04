"""Shared constants and business-rule defaults for SpendSense."""

REQUIRED_CLAIM_COLUMNS: tuple[str, ...] = (
    "claim_id",
    "employee_id",
    "employee_name",
    "department",
    "claim_date",
    "category",
    "merchant",
    "description",
    "amount_inr",
    "payment_mode",
)

REQUIRED_POLICY_COLUMNS: tuple[str, ...] = (
    "category",
    "rule",
    "limit_inr",
)

DUPLICATE_KEY_FIELDS: tuple[str, ...] = (
    "employee_id",
    "claim_date",
    "merchant",
    "amount_inr",
)

REVIEW_STATUS_PENDING: str = "Pending"
REVIEW_STATUS_APPROVED: str = "Approved"
REVIEW_STATUS_REJECTED: str = "Rejected"

VALID_REVIEW_STATUSES: tuple[str, ...] = (
    REVIEW_STATUS_PENDING,
    REVIEW_STATUS_APPROVED,
    REVIEW_STATUS_REJECTED,
)

# Default fallback policy rules if expense_policy.csv is not explicitly uploaded.
DEFAULT_POLICY_LIMITS: dict[str, int] = {
    "Meals": 1500,
    "Travel - Local": 3000,
    "Hotel": 6000,
}
DEFAULT_FINANCE_REVIEW_THRESHOLD_INR: int = 25000

# Supported expense categories across company policy and dataset.
SUPPORTED_CATEGORIES: tuple[str, ...] = (
    "Meals",
    "Travel - Local",
    "Travel - Air",
    "Hotel",
    "Internet & Phone",
    "Office Supplies",
    "Software & Subscriptions",
    "Client Entertainment",
)
