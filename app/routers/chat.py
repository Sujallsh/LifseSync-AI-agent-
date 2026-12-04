import logging
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.database import get_db
from app.db_models import User, ChatHistory
from app.auth import get_current_user
from app.calendar_planner import CalendarServiceError, get_calendar_availability, schedule_sessions
from app.gemini_client import AIServiceError, generate_ai_response, generate_plan
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ChatHistoryItem,
    CalendarPlanRequest,
    CalendarPlanResponse,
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


@router.post("/calendar-plan", response_model=CalendarPlanResponse)
async def create_calendar_plan(
    request: CalendarPlanRequest,
    current_user: User = Depends(get_current_user),
):
    """Suggest calendar-safe sessions and generate a plan for the goal."""
    owner_id = os.getenv("CALENDAR_OWNER_USER_ID", "").strip()
    if not owner_id:
        raise HTTPException(status_code=503, detail="Calendar planning is not configured.")
    if str(current_user.id) != owner_id:
        raise HTTPException(status_code=403, detail="Calendar planning is limited to its owner.")

    try:
        availability = await get_calendar_availability(request.window)
    except CalendarServiceError as error:
        logger.warning("Calendar lookup failed: %s", error)
        raise HTTPException(status_code=503, detail="Calendar availability is unavailable.") from error

    sessions = schedule_sessions(request, availability)
    unplaced = request.session_count - len(sessions)
    plan = None
    if not unplaced:
        try:
            plan = await run_in_threadpool(
                generate_plan,
                f"Goal: {request.goal}\n"
                f"Create a checklist that fits {len(sessions)} session(s) "
                f"of {request.session_minutes} minutes each.",
            )
        except AIServiceError as error:
            logger.warning("Calendar plan generation failed: %s", error)
            raise HTTPException(status_code=503, detail="Planning is temporarily unavailable.") from error
    return CalendarPlanResponse(scheduled_sessions=sessions, unplaced_sessions=unplaced, plan=plan)
