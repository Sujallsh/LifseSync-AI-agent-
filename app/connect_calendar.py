"""One-time local OAuth setup for the LifeSync calendar tool."""

import os

from google_auth_oauthlib.flow import InstalledAppFlow

from app.calendar_mcp_server import CALENDAR_DIR, CALENDAR_SCOPE, TOKEN_FILE


def main() -> None:
    client_file = CALENDAR_DIR / "client.json"
    if not client_file.is_file():
        raise SystemExit("Save your Google Desktop OAuth client JSON as .calendar/client.json.")
    if TOKEN_FILE.exists():
        raise SystemExit("A calendar token already exists. Remove it locally to reconnect.")

    flow = InstalledAppFlow.from_client_secrets_file(client_file, [CALENDAR_SCOPE])
    credentials = flow.run_local_server(host="127.0.0.1", port=0, prompt="consent")
    if not credentials.refresh_token or not credentials.has_scopes([CALENDAR_SCOPE]):
        raise SystemExit("Google did not grant offline calendar availability access.")

    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as token:
        token.write(credentials.to_json())
    print("Calendar connected. Token saved locally in .calendar/token.json.")


if __name__ == "__main__":
    main()
