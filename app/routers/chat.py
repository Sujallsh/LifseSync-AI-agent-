import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.db_models import User, ChatHistory
from app.auth import get_current_user
from app.gemini_client import AIServiceError, generate_ai_response, generate_plan
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ChatHistoryItem,
    PlanRequest,
    PlanResponse,
)
router = APIRouter(prefix="/api/chat", tags=["Chat"])
logger = logging.getLogger(__name__)

@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        ai_reply = generate_ai_response(request.message)
    except AIServiceError as error:
        logger.warning("Chat generation failed: %s", error)
        raise HTTPException(status_code=503, detail="Chat is temporarily unavailable.") from error

    chat_entry = ChatHistory(
        user_id=current_user.id,
        message=request.message,
        response=ai_reply
    )
    db.add(chat_entry)
    db.commit()

    return {"response": ai_reply}

@router.get("/history", response_model=list[ChatHistoryItem])
def get_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return (
        db.query(ChatHistory)
        .filter(ChatHistory.user_id == current_user.id)
        .order_by(ChatHistory.id)
        .all()
    )

@router.post("/plan", response_model=PlanResponse, dependencies=[Depends(get_current_user)])
def create_plan(
    request: PlanRequest,
):
    """
    Creates a structured LifeSync plan for the signed-in user.
    """
    try:
        return generate_plan(request.goal)
    except AIServiceError as error:
        logger.warning("Plan generation failed: %s", error)
        raise HTTPException(status_code=503, detail="Planning is temporarily unavailable.") from error
