"""Send the rendered newsletter via Resend, with inline (cid:) image attachments.

Defaults to a dry run -- pass --send to actually deliver mail. Never silently
sends; per-recipient failures are reported in the result, not swallowed.

Usage:
    python tools/send_email.py --html-file .tmp/newsletter_email_topic.html \
        --subject "This week in X" --attachments-dir .tmp --logo-path brand/newsly_logo.png
    # add --send once you've reviewed the dry run output

Importable:
    from tools.send_email import send_newsletter
    result = send_newsletter(html, subject, from_addr, recipients, attachments, dry_run=True)
"""
import argparse
import base64
import json
import os
from pathlib import Path

import resend

try:
    from tools.common import load_env, require_env, slugify, timestamp, tmp_dir
except ImportError:
    from common import load_env, require_env, slugify, timestamp, tmp_dir


def _build_attachments(attachment_specs):
    """attachment_specs: [{"path": ..., "content_id": ..., "filename": optional}, ...]"""
    built = []
    for spec in attachment_specs:
        data = Path(spec["path"]).read_bytes()
        built.append({
            "filename": spec.get("filename") or Path(spec["path"]).name,
            "content": base64.b64encode(data).decode("ascii"),
            "content_id": spec["content_id"],
        })
    return built


def send_newsletter(html, subject, from_addr, recipients, attachments=None, dry_run=True, from_name=None):
    """Send `html` to every recipient via Resend.

    recipients: [{"email": ..., "name": ...}, ...]
    attachments: [{"path": ..., "content_id": ..., "filename": optional}, ...]
    Returns {"dry_run": bool, "subject": str, "sent": [...], "failed": [...]}.
    Raises only on setup problems (no recipients, missing API key) -- individual
    send failures are captured in "failed", never silently dropped.
    """
    if not recipients:
        raise ValueError("No recipients provided -- refusing to send to an empty list")

    from_header = f"{from_name} <{from_addr}>" if from_name else from_addr
    built_attachments = _build_attachments(attachments or [])

    results = {"dry_run": dry_run, "subject": subject, "sent": [], "failed": []}

    if dry_run:
        for r in recipients:
            results["sent"].append({"email": r["email"], "status": "would_send"})
        return results

    api_key = require_env("RESEND_API_KEY")
    resend.api_key = api_key

    for r in recipients:
        try:
            response = resend.Emails.send({
                "from": from_header,
                "to": [r["email"]],
                "subject": subject,
                "html": html,
                "attachments": built_attachments,
            })
            results["sent"].append({"email": r["email"], "id": response.get("id")})
        except Exception as exc:
            results["failed"].append({"email": r["email"], "error": str(exc)})

    return results


def main():
    load_env()
    parser = argparse.ArgumentParser(description="Send the newsletter via Resend")
    parser.add_argument("--html-file", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--from-email", default=None, help="Defaults to RESEND_FROM_EMAIL in .env")
    parser.add_argument("--from-name", default=None, help="Defaults to RESEND_FROM_NAME in .env")
    parser.add_argument("--to", default=None, help="Single test recipient email (overrides subscribers.csv)")
    parser.add_argument("--to-csv", default=None, help="subscribers.csv path (default repo root)")
    parser.add_argument("--attachments-dir", default=None, help="Dir of PNGs to attach, content_id = filename stem")
    parser.add_argument("--logo-path", default=None, help="Brand logo path, attached as content_id=brand_logo")
    parser.add_argument("--send", action="store_true", help="Actually send (default is a dry run)")
    args = parser.parse_args()

    html = Path(args.html_file).read_text(encoding="utf-8")

    from_addr = args.from_email or os.environ.get("RESEND_FROM_EMAIL")
    from_name = args.from_name or os.environ.get("RESEND_FROM_NAME")
    if not from_addr:
        raise RuntimeError("No from-email given and RESEND_FROM_EMAIL not set in .env")

    if args.to:
        recipients = [{"email": args.to, "name": ""}]
    else:
        try:
            from tools.subscribers import get_active_recipients
        except ImportError:
            from subscribers import get_active_recipients
        recipients = get_active_recipients(args.to_csv)

    attachments = []
    if args.logo_path:
        attachments.append({"path": args.logo_path, "content_id": "brand_logo"})
    if args.attachments_dir:
        for png in sorted(Path(args.attachments_dir).glob("*.png")):
            attachments.append({"path": str(png), "content_id": png.stem})

    result = send_newsletter(
        html, args.subject, from_addr, recipients,
        attachments=attachments, dry_run=not args.send, from_name=from_name,
    )

    slug = slugify(args.subject)
    log_path = tmp_dir() / f"send_log_{slug}_{timestamp()}.json"
    log_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(json.dumps(result, indent=2))
    print(f"Log written to {log_path}")


if __name__ == "__main__":
    main()
