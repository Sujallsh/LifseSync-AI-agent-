from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict

# --- User Schemas ---

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None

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
    message: str

class ChatResponse(BaseModel):
    response: str

class ChatHistoryItem(BaseModel):
    id: int
    user_id: int
    message: str
    response: str
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)