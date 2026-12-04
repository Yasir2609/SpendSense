"""Persistence and business-rule enforcement using SQLAlchemy for Member 4."""

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy import Column, MetaData, String, Table, create_engine, delete, inspect, select, text
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.schemas.review import (
    ClaimRecord,
    FlaggedClaim,
    PolicyFlag,
    PolicySummary,
    ReviewDecision,
    ReviewStatus,
)
from backend.app.services.policy_service import (
    REPO_ROOT,
    evaluate_all_claims,
    load_claims_from_csv,
    load_policy_rules,
)

METADATA = MetaData()

POLICY_REVIEWS_TABLE = Table(
    "policy_reviews",
    METADATA,
    Column("claim_id", String, primary_key=True),
    Column("status", String, nullable=False),
    Column("comment", String, nullable=False, default=""),
    Column("updated_at", String, nullable=False),
)


class ReviewRuleError(Exception):
    """Raised when a business rule, validation check, or DB error blocks an action."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def resolve_database_url(database_url: Optional[str] = None) -> str:
    """Resolve DATABASE_URL to a SQLAlchemy SQLite URL anchored at repo root if relative."""
    raw_url = (database_url or os.getenv("DATABASE_URL") or "sqlite:///./spendsense.db").strip()
    if raw_url.startswith("sqlite:///"):
        raw_path = raw_url[len("sqlite:///") :]
        db_path = Path(raw_path)
        if not db_path.is_absolute():
            db_path = (REPO_ROOT / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"
    return raw_url


class ReviewService:
    """Handles policy evaluation, SQLAlchemy persistence, and approve/reject rules."""

    def __init__(
        self,
        database_url: Optional[str] = None,
        engine: Optional[Engine] = None,
        claims_csv_path: Optional[Path] = None,
        policy_csv_path: Optional[Path] = None,
    ) -> None:
        self.database_url = resolve_database_url(database_url)
        self.engine = engine or create_engine(
            self.database_url,
            connect_args={"check_same_thread": False}
            if self.database_url.startswith("sqlite")
            else {},
        )
        self._session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
        )
        self.claims_csv_path = claims_csv_path
        self.policy_csv_path = policy_csv_path
        self.init_db()

    def init_db(self) -> None:
        """Ensure the policy_reviews table exists in SQLite."""
        try:
            METADATA.create_all(bind=self.engine)
        except SQLAlchemyError as exc:
            raise ReviewRuleError("Failed to initialize policy review storage.", 500) from exc

    def _get_session(self, session: Optional[Session] = None) -> Tuple[Session, bool]:
        if session is not None:
            return session, False
        return self._session_factory(), True

    def load_claims(self, session: Optional[Session] = None) -> List[ClaimRecord]:
        """Load uploaded claims from SQLite, or an explicitly supplied CSV."""
        db, should_close = self._get_session(session)
        try:
            inspector = inspect(self.engine)
            if inspector.has_table("claims"):
                cols = {col["name"] for col in inspector.get_columns("claims")}
                required = {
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
                }
                if required.issubset(cols):
                    rows = db.execute(text("SELECT * FROM claims")).mappings().all()
                    if rows:
                        claims: List[ClaimRecord] = []
                        for row in rows:
                            raw_cat = str(row.get("category") or "").strip()
                            ai_cat = str(row.get("ai_category") or "").strip()
                            effective_cat = ai_cat if (not raw_cat and ai_cat) else raw_cat
                            claims.append(
                                ClaimRecord(
                                    claim_id=str(row["claim_id"]).strip(),
                                    employee_id=str(row["employee_id"]).strip(),
                                    employee_name=str(row["employee_name"]).strip(),
                                    department=str(row["department"]).strip(),
                                    claim_date=str(row["claim_date"]).strip(),
                                    category=effective_cat,
                                    merchant=str(row["merchant"]).strip(),
                                    description=str(row.get("description") or "").strip(),
                                    amount_inr=int(float(row["amount_inr"])),
                                    payment_mode=str(row.get("payment_mode") or "").strip(),
                                )
                            )
                        return claims
        except SQLAlchemyError:
            pass
        finally:
            if should_close:
                db.close()

        # The bundled CSV is a sample users may upload, not an implicit dataset.
        # Keep explicit CSV injection available for callers and tests.
        if self.claims_csv_path is not None:
            return load_claims_from_csv(self.claims_csv_path)
        return []

    def get_all_decisions(self, session: Optional[Session] = None) -> Dict[str, ReviewDecision]:
        """Load all persisted review decisions keyed by claim_id."""
        db, should_close = self._get_session(session)
        try:
            rows = db.execute(select(POLICY_REVIEWS_TABLE)).mappings().all()
            decisions: Dict[str, ReviewDecision] = {}
            for row in rows:
                decisions[row["claim_id"]] = ReviewDecision(
                    claim_id=row["claim_id"],
                    status=ReviewStatus(row["status"]),
                    comment=row["comment"],
                    updated_at=row["updated_at"],
                )
            return decisions
        except SQLAlchemyError as exc:
            raise ReviewRuleError("Unable to read review decisions from database.", 500) from exc
        finally:
            if should_close:
                db.close()

    def get_decision(self, claim_id: str, session: Optional[Session] = None) -> ReviewDecision:
        """Return persisted decision for claim_id, or default Pending if unreviewed."""
        db, should_close = self._get_session(session)
        try:
            row = (
                db.execute(
                    select(POLICY_REVIEWS_TABLE).where(
                        POLICY_REVIEWS_TABLE.c.claim_id == claim_id
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                return ReviewDecision(
                    claim_id=claim_id, status=ReviewStatus.PENDING, comment=""
                )
            return ReviewDecision(
                claim_id=row["claim_id"],
                status=ReviewStatus(row["status"]),
                comment=row["comment"],
                updated_at=row["updated_at"],
            )
        except SQLAlchemyError as exc:
            raise ReviewRuleError("Unable to load claim review status.", 500) from exc
        finally:
            if should_close:
                db.close()

    def _evaluate(
        self,
        claims: Optional[List[ClaimRecord]] = None,
        category_overrides: Optional[Dict[str, str]] = None,
        session: Optional[Session] = None,
    ) -> Tuple[List[ClaimRecord], Dict[str, List[PolicyFlag]]]:
        active_claims = claims if claims is not None else self.load_claims(session=session)
        _, limits = load_policy_rules(self.policy_csv_path)
        flags_map = evaluate_all_claims(
            claims=active_claims,
            limits=limits,
            category_overrides=category_overrides,
        )
        return active_claims, flags_map

    def list_flagged_claims(
        self,
        status_filter: Optional[ReviewStatus] = None,
        rule_filter: Optional[str] = None,
        claims: Optional[List[ClaimRecord]] = None,
        category_overrides: Optional[Dict[str, str]] = None,
        session: Optional[Session] = None,
    ) -> List[FlaggedClaim]:
        """Return all flagged claims with their flags and persisted review status."""
        active_claims, flags_map = self._evaluate(claims, category_overrides, session=session)
        decisions = self.get_all_decisions(session=session)

        flagged: List[FlaggedClaim] = []
        for claim in active_claims:
            flags = flags_map.get(claim.claim_id, [])
            if not flags:
                continue
            if rule_filter and not any(f.rule_code == rule_filter for f in flags):
                continue

            decision = decisions.get(
                claim.claim_id,
                ReviewDecision(claim_id=claim.claim_id, status=ReviewStatus.PENDING, comment=""),
            )
            if status_filter and decision.status != status_filter:
                continue

            flagged.append(FlaggedClaim(claim=claim, flags=flags, review=decision))
        return flagged

    def get_claim_flags(
        self,
        claim_id: str,
        claims: Optional[List[ClaimRecord]] = None,
        category_overrides: Optional[Dict[str, str]] = None,
        session: Optional[Session] = None,
    ) -> FlaggedClaim:
        """Return a single claim with its policy flags and current review decision."""
        active_claims, flags_map = self._evaluate(claims, category_overrides, session=session)
        claim = next((c for c in active_claims if c.claim_id == claim_id), None)
        if not claim:
            raise ReviewRuleError(f"Claim '{claim_id}' was not found.", status_code=404)

        return FlaggedClaim(
            claim=claim,
            flags=flags_map.get(claim.claim_id, []),
            review=self.get_decision(claim.claim_id, session=session),
        )

    def submit_review(
        self,
        claim_id: str,
        status: ReviewStatus,
        comment: str = "",
        claims: Optional[List[ClaimRecord]] = None,
        category_overrides: Optional[Dict[str, str]] = None,
        session: Optional[Session] = None,
    ) -> FlaggedClaim:
        """Validate business rules and persist an Approve/Reject decision in SQLite."""
        detail = self.get_claim_flags(
            claim_id=claim_id,
            claims=claims,
            category_overrides=category_overrides,
            session=session,
        )
        clean_comment = comment.strip()
        rule_codes = {flag.rule_code for flag in detail.flags}

        if status == ReviewStatus.REJECTED and not clean_comment:
            raise ReviewRuleError(
                "A reviewer comment is required when rejecting a claim.",
                status_code=400,
            )

        if status == ReviewStatus.APPROVED:
            if "DUPLICATE" in rule_codes and not clean_comment:
                raise ReviewRuleError(
                    "Duplicate claims cannot be approved without a reviewer comment explaining the override.",
                    status_code=400,
                )
            if "FINANCE_REVIEW" in rule_codes and not clean_comment:
                raise ReviewRuleError(
                    "Claims above ₹25,000 require a Finance review comment before approval.",
                    status_code=400,
                )

        updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        db, should_close = self._get_session(session)
        try:
            stmt = sqlite_insert(POLICY_REVIEWS_TABLE).values(
                claim_id=claim_id,
                status=status.value,
                comment=clean_comment,
                updated_at=updated_at,
            )
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=["claim_id"],
                set_={
                    "status": stmt.excluded.status,
                    "comment": stmt.excluded.comment,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            db.execute(upsert_stmt)
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            raise ReviewRuleError("Failed to save review decision to database.", 500) from exc
        finally:
            if should_close:
                db.close()

        detail.review = ReviewDecision(
            claim_id=claim_id,
            status=status,
            comment=clean_comment,
            updated_at=updated_at,
        )
        return detail

    def reset_all_reviews(self, session: Optional[Session] = None) -> int:
        """Reset all persisted review decisions back to Pending by clearing policy_reviews."""
        db, should_close = self._get_session(session)
        try:
            result = db.execute(delete(POLICY_REVIEWS_TABLE))
            db.commit()
            return int(result.rowcount or 0)
        except SQLAlchemyError as exc:
            db.rollback()
            raise ReviewRuleError("Failed to reset all review decisions.", 500) from exc
        finally:
            if should_close:
                db.close()

    def get_summary(
        self,
        claims: Optional[List[ClaimRecord]] = None,
        category_overrides: Optional[Dict[str, str]] = None,
        session: Optional[Session] = None,
    ) -> PolicySummary:
        """Compute Pending / Approved / Rejected counts across all flagged claims."""
        active_claims, flags_map = self._evaluate(claims, category_overrides, session=session)
        decisions = self.get_all_decisions(session=session)

        total_flagged = 0
        pending_count = 0
        approved_count = 0
        rejected_count = 0
        duplicate_claims_count = 0
        high_value_claims_count = 0

        for claim in active_claims:
            flags = flags_map.get(claim.claim_id, [])
            if not flags:
                continue

            total_flagged += 1
            rule_codes = {flag.rule_code for flag in flags}
            if "DUPLICATE" in rule_codes:
                duplicate_claims_count += 1
            if "FINANCE_REVIEW" in rule_codes:
                high_value_claims_count += 1

            status = decisions.get(
                claim.claim_id,
                ReviewDecision(claim_id=claim.claim_id, status=ReviewStatus.PENDING),
            ).status
            if status == ReviewStatus.APPROVED:
                approved_count += 1
            elif status == ReviewStatus.REJECTED:
                rejected_count += 1
            else:
                pending_count += 1

        return PolicySummary(
            total_claims=len(active_claims),
            total_flagged=total_flagged,
            pending_count=pending_count,
            approved_count=approved_count,
            rejected_count=rejected_count,
            duplicate_claims_count=duplicate_claims_count,
            high_value_claims_count=high_value_claims_count,
        )
