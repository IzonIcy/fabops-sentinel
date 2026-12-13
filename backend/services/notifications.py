"""sends texts and emails when the ai sees something bad (scaring the user lol)"""

import os
import smtplib
import time
from dataclasses import dataclass
from email.message import EmailMessage

from twilio.rest import Client

# just make the client once at startup (twilio is lowkey confusing ngl)
_sms_client = None

# Alert cooldown: don't blow up someone's phone when every frame of a
# failing print triggers an alert. Keyed by (job_id, status).
_last_alert_at: dict[tuple[int, str], float] = {}

DEFAULT_COOLDOWN_SECONDS = 600
DEFAULT_SMTP_PORT = 587


@dataclass(frozen=True)
class EmailConfig:
    """Resolved SMTP settings. Missing settings turn the email path off."""

    host: str
    port: int
    user: str | None
    password: str | None
    sender: str
    recipient: str


def resolve_email_config(environ=None) -> EmailConfig | None:
    """SMTP settings from the environment, or None when email is off.

    Host, from, and to are required. Port defaults to 587. User and password
    are optional, but setting one without the other skips email instead of
    trying a login that cannot work.
    """
    env = os.environ if environ is None else environ
    host = (env.get("SMTP_HOST") or "").strip()
    sender = (env.get("SMTP_FROM") or "").strip()
    recipient = (env.get("SMTP_TO") or "").strip()
    if not host or not sender or not recipient:
        return None

    raw_port = (env.get("SMTP_PORT") or "").strip() or str(DEFAULT_SMTP_PORT)
    try:
        port = int(raw_port)
    except ValueError:
        print(f"[email] SMTP_PORT {raw_port!r} is not a number, skipping email")
        return None
    if not 1 <= port <= 65535:
        print(f"[email] SMTP_PORT {port} is out of range, skipping email")
        return None

    user = (env.get("SMTP_USER") or "").strip() or None
    password = env.get("SMTP_PASSWORD") or None
    if (user is None) != (password is None):
        print("[email] SMTP_USER and SMTP_PASSWORD go together, skipping email")
        return None

    return EmailConfig(
        host=host,
        port=port,
        user=user,
        password=password,
        sender=sender,
        recipient=recipient,
    )


def _smtp_connection(config: EmailConfig):
    """Open the connection the settings ask for. Kept separate so tests can
    stub it without a socket."""
    if config.port == 465:
        return smtplib.SMTP_SSL(config.host, config.port, timeout=10)
    connection = smtplib.SMTP(config.host, config.port, timeout=10)
    connection.ehlo()
    if connection.has_extn("STARTTLS"):
        connection.starttls()
        connection.ehlo()
    return connection


def _email_body(
    machine_name, status, severity, observation, probable_cause, recommended_action
):
    lines = [
        f"FabOps alert for {machine_name}",
        "",
        f"Status: {status.upper()} ({severity})",
        f"AI says: {observation}",
    ]
    if probable_cause:
        lines.append(f"Probable cause: {probable_cause}")
    lines.append(f"Recommended: {recommended_action}")
    return "\n".join(lines)


def send_email(
    machine_name,
    status,
    severity,
    observation,
    probable_cause,
    recommended_action,
    config: EmailConfig | None = None,
):
    """Send the alert as an email. Returns False when SMTP is off or fails."""
    cfg = config or resolve_email_config()
    if cfg is None:
        print("[email] smtp not configured, skipping email")
        return False

    try:
        message = EmailMessage()
        message["Subject"] = f"FabOps alert: {status.upper()} on {machine_name}"
        message["From"] = cfg.sender
        message["To"] = cfg.recipient
        message.set_content(
            _email_body(
                machine_name,
                status,
                severity,
                observation,
                probable_cause,
                recommended_action,
            )
        )
        with _smtp_connection(cfg) as connection:
            if cfg.user:
                connection.login(cfg.user, cfg.password or "")
            connection.send_message(message)
        print(f"[email] alert sent to {cfg.recipient}")
        return True
    except Exception as e:  # noqa: BLE001 - a failed email must not fail the request
        print(f"[email] failed: {e}")
        return False


def _cooldown_seconds() -> int:
    raw = os.getenv("ALERT_COOLDOWN_SECONDS")
    try:
        value = int(raw) if raw is not None else DEFAULT_COOLDOWN_SECONDS
    except ValueError:
        value = DEFAULT_COOLDOWN_SECONDS
    return max(0, value)


def should_send_alert(job_id: int, status: str) -> bool:
    """True when this (job, status) hasn't alerted within the cooldown.

    "stop" severity always alerts — a crashed print is worth repeat texts.
    """
    if status == "stop":
        return True

    now = time.monotonic()
    last = _last_alert_at.get((job_id, status))
    if last is None:
        return True
    return (now - last) >= _cooldown_seconds()


def mark_alert_sent(job_id: int, status: str) -> None:
    """Record that an alert fired so the cooldown window starts."""
    _last_alert_at[(job_id, status)] = time.monotonic()


def reset_alert_cooldowns() -> None:
    """Clear cooldown state (used by tests)."""
    _last_alert_at.clear()


def _get_sms_client():
    """idk why this is a function instead of just doing it at the top but whatever"""
    global _sms_client
    if _sms_client is not None:
        return _sms_client

    sid = os.getenv("TWILIO_ACCOUNT_SID")
    key = os.getenv("TWILIO_API_KEY_SID")
    secret = os.getenv("TWILIO_API_KEY_SECRET")

    if not sid or not key or not secret:
        print("[sms] twilio not configured, skipping texts (no cap)")
        return None

    _sms_client = Client(key, secret, sid)
    return _sms_client


def _send_sms(
    machine_name, status, severity, observation, probable_cause, recommended_action
):
    """Send the Twilio text. Unchanged from when this was the only channel."""
    client = _get_sms_client()
    if client is None:
        return False

    from_num = os.getenv("TWILIO_PHONE_NUMBER")
    to_num = os.getenv("ALERT_PHONE_NUMBER")
    if not from_num or not to_num:
        print("[sms] phone numbers not set in .env (bro set up ur env)")
        return False

    # build the message (this is gonna give the user a heart attack lol)
    msg = f"FabOps Alert - {machine_name}\n"
    msg += f"Status: {status.upper()} ({severity})\n"
    msg += f"AI says: {observation[:120]}\n"
    if probable_cause:
        msg += f"Probable cause: {probable_cause[:80]}\n"
    msg += f"Recommended: {recommended_action[:80]}"

    try:
        client.messages.create(body=msg, from_=from_num, to=to_num)
        print(f"[sms] text sent to {to_num} (they gonna freak out fr fr)")
        return True
    except Exception as e:  # noqa: BLE001 - a failed text must not fail the request
        print(f"[sms] failed (twilio refund plz): {e}")
        return False


def send_alert(
    machine_name, status, severity, observation, probable_cause, recommended_action
):
    """Alert on every configured channel. True when at least one went out.

    The SMS goes first and its failure is caught, so a broken mail server can
    never stop the text.
    """
    sms_sent = _send_sms(
        machine_name,
        status,
        severity,
        observation,
        probable_cause,
        recommended_action,
    )
    email_sent = send_email(
        machine_name,
        status,
        severity,
        observation,
        probable_cause,
        recommended_action,
    )
    return sms_sent or email_sent
