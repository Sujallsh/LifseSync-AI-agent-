# LifeSync Agent

**An AI planning workspace for everyday goals.** LifeSync turns a natural-language goal into an ordered checklist with time estimates, assumptions, and a materials list. If an essential detail is missing, it asks a focused follow-up question.

HTML/CSS/JavaScript · FastAPI · Google Gemini · MCP · Google Calendar · SQLite

![LifeSync Planning Studio in demo mode, showing the goal planner and a calendar availability preview](docs/images/lifesync-planning-studio.png)

## What it does

- **Plan a goal:** Turn a goal into an interactive checklist with time estimates.
- **Ask for clarification:** Identify a missing detail and return a question before building the plan.
- **Plan around your calendar:** Use a read-only MCP tool to find space for work sessions on your primary Google Calendar.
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
| `CALENDAR_MODE` | Use `demo` for sample availability or `google` for a connected calendar. |
| `CALENDAR_OWNER_USER_ID` | Optional. Enables the calendar API for a single LifeSync user. |

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open the [LifeSync workspace](http://127.0.0.1:8000/workspace/) and select an example in **Planner** or choose **Find sessions** in **Calendar**. This browser demo uses sample data and needs neither a Gemini API key nor Google authorization. Sign in or create an account to use the live API. The browser keeps your sign-in only until refresh or sign-out.

[Swagger UI](http://127.0.0.1:8000/docs) is also available for testing the API directly. SQLite creates `smartlife.db` on startup.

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
| `GET /workspace/` | Public | Open the planning studio |
| `POST /api/auth/signup` | Public | Register and receive a JWT |
| `POST /api/auth/login` | Public | Sign in and receive a JWT |
| `GET /api/auth/verify` | Bearer token | Retrieve the authenticated profile |
| `POST /api/chat` | Bearer token | Generate and save a chat exchange |
| `GET /api/chat/history` | Bearer token | List the signed-in user's saved exchanges |
| `POST /api/chat/plan` | Bearer token | Generate a plan or a clarification question |
| `POST /api/chat/calendar-plan` | Configured owner | Suggest sessions around calendar conflicts and generate a checklist |

## Calendar-aware planning with MCP

LifeSync starts a local MCP server over **stdio** and calls its `get_calendar_availability` tool. The tool queries Google Calendar's [FreeBusy endpoint](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query) for busy intervals on the primary calendar. LifeSync fits fixed-length sessions into the gaps. Gemini receives the goal and session lengths to generate a checklist. Calendar timestamps, event details, and OAuth credentials stay out of the Gemini request. The suggested sessions do not create or modify events.

### Test the MCP server with a sample calendar

1. Sign up or log in and open `GET /api/auth/verify` in Swagger to find your LifeSync user ID.
2. Set `CALENDAR_OWNER_USER_ID` in `.env` to that ID and `CALENDAR_MODE=demo`. Restart LifeSync.
3. Authorize as that user and call `POST /api/chat/calendar-plan` with the example below. A four-hour demo window has its second hour marked busy, so it offers 09:00 and 11:00 for two one-hour sessions. The checklist uses the configured Gemini API key.

```json
{
  "goal": "Practice common interview questions",
  "window": {
    "start": "2030-06-10T09:00:00+08:00",
    "end": "2030-06-10T13:00:00+08:00"
  },
  "session_minutes": 60,
  "session_count": 2
}
```

Use the dates and time offsets for the hours you want LifeSync to consider. A window can span up to seven days. If there is too little time, the response includes the sessions that fit and the number that could not be placed. Expand the window or shorten your sessions to get a full plan.

### Connect Google Calendar

This setup is for one owner on a local LifeSync instance. Only the configured LifeSync user ID can access calendar planning.

1. In Google Cloud, enable the **Google Calendar API**, configure the OAuth consent screen, and create a **Desktop app** OAuth client. If the consent screen is in testing mode, add your Google account as a test user. See [Google's Python quickstart](https://developers.google.com/workspace/calendar/api/quickstart/python) for the console steps.
2. Save the downloaded Desktop client JSON as `.calendar/client.json` in the repo. Run the following command, then choose the Google account whose primary calendar you want to use:

   ```powershell
   .\.venv\Scripts\python.exe -m app.connect_calendar
   ```

3. Set `CALENDAR_MODE=google` and make sure `CALENDAR_OWNER_USER_ID` matches your existing LifeSync account. Restart LifeSync, sign in to the workspace, and use **Calendar** with your own dates.

The helper requests only the `calendar.freebusy` scope. It saves the refreshable token in `.calendar/token.json`. Git ignores the entire `.calendar/` directory. If you recreate the SQLite database, clear the owner setting until you have verified the new owner's user ID.

## Architecture

```mermaid
flowchart LR
    Client["Planning Studio or Swagger UI"] <--> API["FastAPI and JWT auth"]
    API <--> AI["Gemini client"]
    AI --> Schema["Pydantic plan validation"]
    Schema --> API
    API <--> DB[("SQLite via SQLAlchemy")]
    API <-->|"MCP over stdio"| Calendar["Calendar availability tool"]
    Calendar <-->|"OAuth and FreeBusy"| Google["Google Calendar"]
```

Gemini receives the current input for each chat or plan request. LifeSync validates plan responses with Pydantic before returning them. SQLite stores user accounts and chat exchanges. Plans are returned directly to the caller.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite uses an in-memory database and a stubbed Gemini client. It covers authentication, per-user chat history, both planning branches, invalid input, and unavailable AI responses. The calendar test runs the actual MCP server in demo mode and checks that scheduling avoids a busy interval and is limited to the configured owner.
