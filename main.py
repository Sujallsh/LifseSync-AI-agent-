from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.routers import auth, chat
from app.database import Base, engine
import app.db_models  # Ensure models are imported so they are registered with SQLAlchemy


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="LifeSync API",
    description="Turn an everyday goal into a structured plan, or chat with Gemini.",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [
    "http://localhost:5173",  # Vite / React dev server
    "http://localhost:3000",  # Next.js dev server
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.mount(
    "/workspace",
    StaticFiles(directory=Path(__file__).resolve().parent / "frontend", html=True),
    name="workspace",
)

@app.get("/")
def root():
    return {"status": "online", "message": "LifeSyncAgent API is running."}
