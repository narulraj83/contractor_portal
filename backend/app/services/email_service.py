"""Email delivery. Uses SMTP when configured; otherwise writes .eml files to the outbox
folder so the portal runs locally without any paid / external service."""

from __future__ import annotations

import logging
import smtplib
import ssl
import uuid
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.config import get_settings

log = logging.getLogger(__name__)
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mailer")


def _build(to: str, subject: str, body: str) -> EmailMessage:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


def _smtp_send(msg: EmailMessage) -> None:
    s = get_settings()
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
            if s.smtp_use_tls:
                smtp.starttls(context=ssl.create_default_context())
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except Exception:  # pragma: no cover - network
        log.exception("SMTP send failed to %s", msg["To"])


def deliver(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = _build(to, subject, body)
    if s.smtp_host:
        _pool.submit(_smtp_send, msg)
        return
    s.email_outbox_dir.mkdir(parents=True, exist_ok=True)
    (s.email_outbox_dir / f"{uuid.uuid4().hex}.eml").write_bytes(bytes(msg))


def queue_email(db: Session, to: str | None, subject: str, body: str) -> str:
    """Queue an email to be delivered only after the surrounding transaction commits.
    Returns the expected delivery channel: SENT (SMTP) | OUTBOX | SKIPPED."""
    if not to:
        return "SKIPPED"
    db.info.setdefault("pending_emails", []).append((to, subject, body))
    return "SENT" if get_settings().smtp_host else "OUTBOX"


@event.listens_for(Session, "after_commit")
def _flush_pending(session: Session) -> None:
    pending = session.info.pop("pending_emails", [])
    for to, subject, body in pending:
        try:
            deliver(to, subject, body)
        except Exception:  # pragma: no cover
            log.exception("Email delivery failed")


@event.listens_for(Session, "after_rollback")
def _drop_pending(session: Session) -> None:
    session.info.pop("pending_emails", None)
