import unittest
from datetime import datetime
from unittest.mock import patch

from app.calendar_mcp_server import CALENDAR_SCOPE, FREE_BUSY_URL, get_calendar_availability


class GoogleCalendarTests(unittest.TestCase):
    def test_freebusy_uses_primary_calendar_and_rejects_provider_errors(self):
        start = datetime.fromisoformat("2030-06-10T09:00:00+08:00")
        end = datetime.fromisoformat("2030-06-10T13:00:00+08:00")
        with (
            patch.dict("os.environ", {"CALENDAR_MODE": "google"}),
            patch("app.calendar_mcp_server.Credentials.from_authorized_user_file") as credentials,
            patch("app.calendar_mcp_server.AuthorizedSession") as authorized_session,
        ):
            post = authorized_session.return_value.__enter__.return_value.post
            response = post.return_value
            response.json.return_value = {"calendars": {"primary@example.com": {
                "busy": [{"start": "2030-06-10T02:00:00Z", "end": "2030-06-10T03:00:00Z"}]
            }}}

            result = get_calendar_availability(start, end)
            self.assertEqual(result.busy[0].start, datetime.fromisoformat("2030-06-10T10:00:00+08:00"))
            self.assertEqual(credentials.call_args.args[1], [CALENDAR_SCOPE])
            post.assert_called_once_with(FREE_BUSY_URL, json={
                "timeMin": start.isoformat(),
                "timeMax": end.isoformat(),
                "items": [{"id": "primary"}],
            }, timeout=10)

            response.json.return_value["calendars"]["primary@example.com"]["errors"] = [
                {"reason": "notFound"},
            ]
            with self.assertRaisesRegex(RuntimeError, "availability is unavailable"):
                get_calendar_availability(start, end)
