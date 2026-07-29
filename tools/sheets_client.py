"""OAuth + Google Sheets append helper, used by tools/archive_server.py.

One-time setup (Google Cloud project, OAuth consent screen, Desktop-app Client ID,
credentials.json, the actual Sheet + tabs) is documented in the "Archiving to Google
Sheets" section of workflows/create_newsletter.md -- this module assumes that's
already done.

Usage: not meant to be run directly -- see tools/archive_server.py.

Importable:
    from tools.sheets_client import append_archive_row
    append_archive_row("newsletter", "Some Article", "A short excerpt", "file:///.../output.html#section-0")
"""
import datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

try:
    from tools.common import REPO_ROOT, require_env
except ImportError:
    from common import REPO_ROOT, require_env

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
CREDENTIALS_PATH = REPO_ROOT / "credentials.json"
TOKEN_PATH = REPO_ROOT / "token.json"

TAB_BY_TYPE = {
    "newsletter": "Newsletters",
    "research": "Research",
}


def get_credentials():
    """Return valid OAuth credentials, running the browser consent flow on first use."""
    if not CREDENTIALS_PATH.exists():
        raise RuntimeError(
            f"Missing {CREDENTIALS_PATH} -- download an OAuth Desktop-app Client ID "
            "from Google Cloud Console and save it there (see workflows/create_newsletter.md)."
        )

    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")

    return creds


def _is_already_archived(service, spreadsheet_id, tab_name, link):
    """Check column C (link) of the tab for an existing exact match."""
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=f"{tab_name}!C:C",
    ).execute()
    existing_links = {row[0] for row in result.get("values", []) if row}
    return link in existing_links


def append_archive_row(item_type, name, description, link):
    """Append one row to the Newsletters or Research tab, unless that link is already there.

    item_type: "newsletter" | "research"
    Returns True if a row was appended, False if `link` was already archived
    (the Sheet itself is the source of truth for dedup, so re-clicking Archive
    after reopening the page -- with no in-page memory of prior clicks -- is safe).
    Raises ValueError on a bad item_type, or the underlying googleapiclient
    exception on an API/auth failure -- callers (archive_server.py) turn that
    into a 502 rather than swallowing it.
    """
    tab_name = TAB_BY_TYPE.get(item_type)
    if tab_name is None:
        raise ValueError(f"Unknown archive item_type: {item_type!r} (expected 'newsletter' or 'research')")

    spreadsheet_id = require_env("GOOGLE_SHEETS_SPREADSHEET_ID")
    creds = get_credentials()
    service = build("sheets", "v4", credentials=creds)

    if _is_already_archived(service, spreadsheet_id, tab_name, link):
        return False

    archived_at = datetime.datetime.now().isoformat(timespec="seconds")
    service.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=f"{tab_name}!A:D",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body={"values": [[name, description, link, archived_at]]},
    ).execute()
    return True
