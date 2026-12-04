"""API endpoint for Ask SpendSense natural language questions."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.database.repository import get_all_claims
from app.schemas.ask import AskQuestionRequest
from app.services.ai_service import AIServiceError
from app.services.ask_service import answer_spending_question
from app.utils.helpers import build_response

router = APIRouter(prefix=settings.API_V1_PREFIX, tags=["Ask SpendSense"])


@router.post("/ask")
def ask_spendsense(request: AskQuestionRequest, db: Session = Depends(get_db)):
    """Answer a question using database claims and calculated figures."""
    try:
        claims = get_all_claims(db)
        if not claims:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=build_response(False, "Upload expense claims before asking a question.", {}),
            )
        result = answer_spending_question(request.question.strip(), claims)
        return build_response(True, "Spending question answered.", result)
    except AIServiceError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_response(False, f"Could not answer this question: {exc}", {}),
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(False, "Could not answer this spending question. Please try again.", {}),
        )
