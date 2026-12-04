"""MCP client and deterministic placement of calendar sessions."""

import os
import sys
from asyncio import timeout
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.schemas import CalendarAvailability, CalendarPlanRequest, CalendarWindow


class CalendarServiceError(RuntimeError):
    """The MCP server could not return usable availability."""


async def get_calendar_availability(window: CalendarWindow) -> CalendarAvailability:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.calendar_mcp_server"],
        cwd=Path(__file__).resolve().parents[1],
        env={"CALENDAR_MODE": os.getenv("CALENDAR_MODE", "google")},
    )
    try:
        async with timeout(30):
            async with stdio_client(server) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(
                        "get_calendar_availability", window.model_dump(mode="json")
                    )
        if result.isError:
            raise CalendarServiceError("Calendar tool reported an error.")
        return CalendarAvailability.model_validate(result.structuredContent)
    except Exception as error:
        raise CalendarServiceError("Calendar availability is unavailable.") from error


def schedule_sessions(
    request: CalendarPlanRequest, availability: CalendarAvailability
) -> list[CalendarWindow]:
    """Place fixed-length sessions in the earliest gaps inside the requested window."""
    duration = timedelta(minutes=request.session_minutes)
    cursor = request.window.start
    end = request.window.end
    sessions = []

    # A sentinel at the end accounts for the final gap (and a completely empty calendar).
    blocked = [(item.start, item.end) for item in availability.busy if item.start < end]
    blocked.append((end, end))
    for busy_start, busy_end in sorted(blocked):
        while busy_start - cursor >= duration:
            sessions.append(CalendarWindow(start=cursor, end=cursor + duration))
            if len(sessions) == request.session_count:
                return sessions
            cursor += duration
        if busy_end > cursor:
            cursor = busy_end.astimezone(request.window.start.tzinfo)
    return sessions
