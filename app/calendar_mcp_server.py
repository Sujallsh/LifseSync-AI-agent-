"""Local MCP server for Google Calendar free/busy information."""

import os
from datetime import timedelta
from pathlib import Path

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime

from app.schemas import CalendarWindow, CalendarAvailability

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.freebusy"
CALENDAR_DIR = Path(__file__).resolve().parents[1] / ".calendar"
TOKEN_FILE = CALENDAR_DIR / "token.json"
FREE_BUSY_URL = "https://www.googleapis.com/calendar/v3/freeBusy"

server = FastMCP("LifeSync Calendar")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def get_calendar_availability(start: AwareDatetime, end: AwareDatetime) -> CalendarAvailability:
    """Get busy intervals for the primary calendar between two offset-aware timestamps."""
    window = CalendarWindow(start=start, end=end)
    if window.end - window.start > timedelta(days=7):
        raise ValueError("Calendar lookups are limited to seven days.")
    mode = os.getenv("CALENDAR_MODE", "google")
    if mode == "demo":
        length = window.end - window.start
        if length < timedelta(minutes=15):
            return CalendarAvailability(busy=[])
        return CalendarAvailability(busy=[
            CalendarWindow(start=window.start + length / 4, end=window.start + length / 2)
        ])
    if mode != "google":
        raise ValueError("Invalid calendar mode.")

    try:
        credentials = Credentials.from_authorized_user_file(TOKEN_FILE, [CALENDAR_SCOPE])
        with AuthorizedSession(credentials, refresh_timeout=10, max_refresh_attempts=1) as session:
            response = session.post(FREE_BUSY_URL, json={
                "timeMin": window.start.isoformat(),
                "timeMax": window.end.isoformat(),
                "items": [{"id": "primary"}],
            }, timeout=10)
            response.raise_for_status()
            calendars = response.json()["calendars"]
            # Google can key the result by the calendar's canonical ID.
            if len(calendars) != 1:
                raise ValueError("Unexpected calendar response.")
            calendar = next(iter(calendars.values()))
            if calendar.get("errors"):
                raise ValueError("Google could not read the calendar.")
            return CalendarAvailability.model_validate({"busy": calendar["busy"]})
    except Exception:
        # Credential paths, Google responses, and account identifiers stay out of tool errors.
        raise RuntimeError("Primary calendar availability is unavailable.") from None


if __name__ == "__main__":
    server.run(transport="stdio")
