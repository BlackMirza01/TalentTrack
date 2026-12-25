"""Write emails to outbox/ instead of sending — keeps demos offline-friendly."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from ..config import OUTBOX_DIR, get_settings


def _header(value: str) -> str:
    """Collapse line breaks so a value cannot inject extra headers."""
    return re.sub(r"[\r\n]+", " ", value).strip()


def write_email(*, to: str, subject: str, body: str, attachment_name: str | None = None, attachment: str | None = None) -> Path:
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S%f")
    to = _header(to)
    subject = _header(subject)
    safe_to = re.sub(r"[^A-Za-z0-9._-]", "_", to.replace("@", "_at_"))
    path = OUTBOX_DIR / f"{stamp}_{safe_to}.eml.txt"
    settings = get_settings()
    lines = [
        f"From: noreply@{settings.company_name.lower().replace(' ', '')}.local",
        f"To: {to}",
        f"Subject: {subject}",
        f"Date: {datetime.utcnow().isoformat()}Z",
        "",
        body,
        "",
    ]
    if attachment_name and attachment:
        lines.append(f"--- attachment: {attachment_name} ---")
        lines.append(attachment)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
