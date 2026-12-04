from datetime import datetime, timedelta
from typing import Annotated, Optional
from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, StringConstraints,
    field_validator, model_validator,
)

PromptText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]

# --- User Schemas ---

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: Optional[str] = None

    @field_validator("password")
    @classmethod
    def validate_bcrypt_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes.")
        if "\x00" in value:
            raise ValueError("Password must not contain null characters.")
        return value

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    name: Optional[str] = None
    created_at: datetime

    # Allows Pydantic to read SQLAlchemy ORM objects directly
    model_config = ConfigDict(from_attributes=True)


# --- Authentication Token Schemas ---

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class TokenData(BaseModel):
    user_id: Optional[int] = None


# --- Chat Schemas ---

class ChatRequest(BaseModel):
    message: PromptText

class ChatResponse(BaseModel):
    response: str

class ChatHistoryItem(BaseModel):
    id: int
    user_id: int
    message: str
    response: str
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


# --- Planning Schemas ---

class PlanRequest(BaseModel):
    """A goal the user wants LifeSync to turn into a practical plan."""
    goal: PromptText


class PlanStep(BaseModel):
    """One ordered, actionable step in a plan."""
    order: int
    instruction: str
    duration_minutes: int


class PlanResponse(BaseModel):
    """A planning result, or one question needed before creating it."""
    needs_clarification: bool
    question: Optional[str] = None
    title: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)
    steps: list[PlanStep] = Field(default_factory=list)
    shopping_list: list[str] = Field(default_factory=list)
    total_minutes: Optional[int] = None
    tips: list[str] = Field(default_factory=list)


class CalendarWindow(BaseModel):
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def validate_order(self):
        if self.end <= self.start:
            raise ValueError("End must be after start.")
        return self


class CalendarAvailability(BaseModel):
    busy: list[CalendarWindow]


class CalendarPlanRequest(PlanRequest):
    window: CalendarWindow
    session_minutes: int = Field(default=60, ge=15, le=240)
    session_count: int = Field(default=1, ge=1, le=12)

    @field_validator("window")
    @classmethod
    def validate_window(cls, window: CalendarWindow) -> CalendarWindow:
        if window.end - window.start > timedelta(days=7):
            raise ValueError("The planning window may span at most seven days.")
        return window


class CalendarPlanResponse(BaseModel):
    scheduled_sessions: list[CalendarWindow]
    unplaced_sessions: int
    plan: PlanResponse | None = None
