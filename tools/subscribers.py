"""Read/manage subscribers.csv -- the newsletter recipient list.

Schema: email,name,status,subscribed_at,unsubscribed_at
status is one of: active, unsubscribed. Removing never deletes a row -- it flips
status to unsubscribed and stamps unsubscribed_at, keeping an audit trail.

Usage:
    python tools/subscribers.py --list
    python tools/subscribers.py --add someone@example.com --name "Someone"
    python tools/subscribers.py --remove someone@example.com

Importable:
    from tools.subscribers import get_active_recipients
    recipients = get_active_recipients()
"""
import argparse
import csv
import datetime
from pathlib import Path

try:
    from tools.common import REPO_ROOT
except ImportError:
    from common import REPO_ROOT

FIELDNAMES = ["email", "name", "status", "subscribed_at", "unsubscribed_at"]
DEFAULT_CSV_PATH = REPO_ROOT / "subscribers.csv"


def _csv_path(csv_path=None):
    return Path(csv_path) if csv_path else DEFAULT_CSV_PATH


def _read_rows(csv_path=None):
    path = _csv_path(csv_path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_rows(rows, csv_path=None):
    path = _csv_path(csv_path)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def get_active_recipients(csv_path=None):
    """Return [{email, name}, ...] for every row with status == active."""
    rows = _read_rows(csv_path)
    return [{"email": r["email"], "name": r.get("name", "")} for r in rows if r.get("status") == "active"]


def add_subscriber(email, name="", csv_path=None):
    rows = _read_rows(csv_path)
    for r in rows:
        if r["email"].lower() == email.lower():
            r["status"] = "active"
            r["name"] = name or r.get("name", "")
            r["unsubscribed_at"] = ""
            _write_rows(rows, csv_path)
            return
    rows.append({
        "email": email,
        "name": name,
        "status": "active",
        "subscribed_at": datetime.date.today().isoformat(),
        "unsubscribed_at": "",
    })
    _write_rows(rows, csv_path)


def remove_subscriber(email, csv_path=None):
    rows = _read_rows(csv_path)
    found = False
    for r in rows:
        if r["email"].lower() == email.lower():
            r["status"] = "unsubscribed"
            r["unsubscribed_at"] = datetime.date.today().isoformat()
            found = True
    if not found:
        raise ValueError(f"No subscriber found with email: {email}")
    _write_rows(rows, csv_path)


def main():
    parser = argparse.ArgumentParser(description="Manage subscribers.csv")
    parser.add_argument("--csv", default=None, help="Path to subscribers.csv (default: repo root)")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--add", metavar="EMAIL")
    parser.add_argument("--name", default="", help="Name to use with --add")
    parser.add_argument("--remove", metavar="EMAIL")
    args = parser.parse_args()

    if args.add:
        add_subscriber(args.add, name=args.name, csv_path=args.csv)
        print(f"Added/reactivated {args.add}")
    elif args.remove:
        remove_subscriber(args.remove, csv_path=args.csv)
        print(f"Unsubscribed {args.remove}")
    elif args.list:
        rows = _read_rows(args.csv)
        if not rows:
            print("No subscribers found.")
        for r in rows:
            print(f"{r['email']:<35} {r['status']:<12} {r.get('name', '')}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
