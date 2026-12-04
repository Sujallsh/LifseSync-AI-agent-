# LifeSync Agent

**An AI planning API for everyday goals.** LifeSync turns a natural-language goal into an ordered checklist with time estimates, assumptions, and a materials list. If an essential detail is missing, it asks a focused follow-up question.

Python · FastAPI · Google Gemini · Pydantic · SQLAlchemy · SQLite

## What it does

- **Plan a goal:** Generate structured JSON that a client can render as a checklist.
- **Ask for clarification:** Identify a missing detail and return a question before building the plan.
- **Chat and review history:** Save AI replies and retrieve them through a JWT-protected, per-user history endpoint.

## Quick start

The project was verified with Python 3.14. From the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

On macOS or Linux, use `.venv/bin/python` and `cp .env.example .env`. Configure the following in `.env` before starting the app:

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | JWT signing secret. Paste the generated value here. |
| `GEMINI_API_KEY` | Required for live chat and planning. |
| `GEMINI_MODEL` | Optional model override. Defaults to `gemini-3.6-flash`. |

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs). SQLite creates `smartlife.db` on startup.

## Try it in Swagger

1. Sign up through `POST /api/auth/signup` with an email and a password of at least eight characters. Paste the returned `access_token` into Swagger's **Authorize** dialog.
2. In `POST /api/chat/plan`, send the goal below to see ordered steps and time estimates.
3. Try a broader goal such as “Help me plan a trip” to explore the clarification flow. To continue, submit the original goal with the added details in a new request.
4. Send a message with `POST /api/chat`, then retrieve the exchange with `GET /api/chat/history`.

```json
{
  "goal": "Prepare three vegetarian lunches in 60 minutes using chickpeas, rice, and spinach."
}
```

A plan response includes `title`, `assumptions`, `steps`, `shopping_list`, `total_minutes`, and `tips`. Each step has an order, an instruction, and a duration in minutes. When the model needs more information, the response sets `needs_clarification` to `true` and provides a `question`.

## API reference

| Endpoint | Access | Purpose |
| --- | --- | --- |
| `GET /` | Public | Check that the API is running |
| `POST /api/auth/signup` | Public | Register and receive a JWT |
| `POST /api/auth/login` | Public | Sign in and receive a JWT |
| `GET /api/auth/verify` | Bearer token | Retrieve the authenticated profile |
| `POST /api/chat` | Bearer token | Generate and save a chat exchange |
| `GET /api/chat/history` | Bearer token | List the signed-in user's saved exchanges |
| `POST /api/chat/plan` | Bearer token | Generate a plan or a clarification question |

## Architecture

```mermaid
flowchart LR
    Client["Client or Swagger UI"] <--> API["FastAPI and JWT auth"]
    API <--> AI["Gemini client"]
    AI --> Schema["Pydantic plan validation"]
    Schema --> API
    API <--> DB[("SQLite via SQLAlchemy")]
```

Gemini receives the current input for each chat or plan request. LifeSync validates plan responses with Pydantic before returning them. SQLite stores user accounts and chat exchanges. Plans are returned directly to the caller.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite uses an in-memory database and a stubbed Gemini client. It covers authentication, per-user chat history, both planning branches, invalid input, and unavailable AI responses.
