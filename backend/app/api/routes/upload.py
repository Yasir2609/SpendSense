"""API routes for uploading expense claims and policy CSV files."""

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, settings
from app.database.connection import get_db
from app.services.data_service import get_overview_summary, import_csv_data
from app.utils.helpers import build_response

router = APIRouter(prefix=settings.API_V1_PREFIX, tags=["Upload"])

_SAMPLE_DIR = BASE_DIR / "P1_SpendSense_Data"
_SAMPLE_CLAIMS_PATH = _SAMPLE_DIR / "expense_claims.csv"
_SAMPLE_POLICY_PATH = _SAMPLE_DIR / "expense_policy.csv"


async def _read_csv_upload(
    upload_file: UploadFile | None,
    label: str,
) -> bytes | None:
    """Validate that an uploaded file is a .csv and return its raw bytes."""
    if upload_file is None:
        return None
    filename = (upload_file.filename or "").strip()
    if not filename.lower().endswith(".csv"):
        raise ValueError(
            f"Invalid {label} file '{filename or 'unknown'}'. Please upload a .csv file."
        )
    return await upload_file.read()


def _build_upload_message(has_claims: bool, has_policy: bool) -> str:
    """Return a clear status message matching which CSV file(s) were imported."""
    if has_claims and has_policy:
        return "Claims and policy CSVs imported successfully"
    if has_claims:
        return "Claims CSV imported successfully"
    return "Policy CSV imported successfully"


@router.post("/upload")
async def upload_csv_files(
    claims_file: UploadFile | None = File(default=None),
    policy_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    """Upload and import expense_claims.csv and/or expense_policy.csv into SQLite."""
    if claims_file is None and policy_file is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=build_response(
                success=False,
                message="Please upload at least one CSV file (expense_claims.csv or expense_policy.csv).",
                data={},
            ),
        )

    try:
        claims_bytes = await _read_csv_upload(claims_file, "claims")
        policy_bytes = await _read_csv_upload(policy_file, "policy")
        summary = import_csv_data(
            db,
            claims_bytes=claims_bytes,
            policy_bytes=policy_bytes,
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=build_response(
                success=False,
                message=str(exc),
                data={},
            ),
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to import CSV data into the database.",
                data={},
            ),
        )

    return build_response(
        success=True,
        message=_build_upload_message(
            has_claims=claims_bytes is not None,
            has_policy=policy_bytes is not None,
        ),
        data=summary.model_dump(),
    )


@router.post("/upload/sample")
def load_sample_dataset(db: Session = Depends(get_db)):
    """Load the bundled P1_SpendSense_Data sample claims and policy CSVs into SQLite."""
    if not _SAMPLE_CLAIMS_PATH.exists() or not _SAMPLE_POLICY_PATH.exists():
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=build_response(
                success=False,
                message="Sample dataset files were not found in P1_SpendSense_Data.",
                data={},
            ),
        )

    try:
        claims_bytes = _SAMPLE_CLAIMS_PATH.read_bytes()
        policy_bytes = _SAMPLE_POLICY_PATH.read_bytes()
        summary = import_csv_data(
            db,
            claims_bytes=claims_bytes,
            policy_bytes=policy_bytes,
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=build_response(
                success=False,
                message=str(exc),
                data={},
            ),
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to load sample dataset into the database.",
                data={},
            ),
        )

    return build_response(
        success=True,
        message="Sample dataset loaded successfully",
        data=summary.model_dump(),
    )


@router.get("/upload/overview")
def get_upload_overview(db: Session = Depends(get_db)):
    """Return persisted overview counts, date range, and preview claims from SQLite."""
    try:
        summary = get_overview_summary(db)
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to retrieve overview data from the database.",
                data={},
            ),
        )

    return build_response(
        success=True,
        message="Overview retrieved successfully",
        data=summary.model_dump(),
    )
