from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.db_models import User, ChatHistory
from app.schemas import ChatRequest, ChatResponse, ChatHistoryItem
from app.auth import get_current_user
from app.gemini_client import generate_ai_response

router = APIRouter(prefix="/api/chat", tags=["Chat"])

@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        ai_reply = generate_ai_response(request.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

    chat_entry = ChatHistory(
        user_id=current_user.id,
        message=request.message,
        response=ai_reply
    )
    db.add(chat_entry)
    db.commit()

    return {"response": ai_reply}

@router.get("/history", response_model=List[ChatHistoryItem])
def get_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id).all()