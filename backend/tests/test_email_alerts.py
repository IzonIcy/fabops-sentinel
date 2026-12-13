"""email alerts: SMTP settings, a stubbed sender, and the SMS hand-off"""

import pytest
from services import notifications

SMTP_KEYS = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "SMTP_FROM",
    "SMTP_TO",
)
TWILIO_KEYS = (
    "TWILIO_ACCOUNT_SID",
    "TWILIO_API_KEY_SID",
    "TWILIO_API_KEY_SECRET",
    "TWILIO_PHONE_NUMBER",
    "ALERT_PHONE_NUMBER",
)


@pytest.fixture(autouse=True)
def clean_alert_env(monkeypatch):
    for key in SMTP_KEYS + TWILIO_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(notifications, "_sms_client", None)


class FakeSMTP:
    """Stands in for an smtplib.SMTP connection. No socket is opened."""

    def __init__(self, sent, fail_on=None):
        self.sent = sent
        self.fail_on = fail_on
        self.logins = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def login(self, user, password):
        self.logins.append((user, password))
        if self.fail_on == "login":
            raise OSError("login refused")

    def send_message(self, message):
        if self.fail_on == "send":
            raise OSError("connection reset")
        login = self.logins[-1] if self.logins else None
        self.sent.append((login, message))


class FakeMessages:
    def __init__(self):
        self.sent = []

    def create(self, body, from_, to):
        self.sent.append({"body": body, "from_": from_, "to": to})


class FakeSMSClient:
    def __init__(self):
        self.messages = FakeMessages()


def _configure_smtp(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "2525")
    monkeypatch.setenv("SMTP_USER", "smtp-user")
    monkeypatch.setenv("SMTP_PASSWORD", "smtp-pass")
    monkeypatch.setenv("SMTP_FROM", "fabops@example.com")
    monkeypatch.setenv("SMTP_TO", "ryan@example.com")


def test_smtp_settings_resolve(monkeypatch):
    _configure_smtp(monkeypatch)

    config = notifications.resolve_email_config()

    assert config == notifications.EmailConfig(
        host="smtp.example.com",
        port=2525,
        user="smtp-user",
        password="smtp-pass",
        sender="fabops@example.com",
        recipient="ryan@example.com",
    )


def test_port_defaults_and_login_is_optional():
    config = notifications.resolve_email_config(
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_FROM": "fabops@example.com",
            "SMTP_TO": "ryan@example.com",
        }
    )

    assert config.port == notifications.DEFAULT_SMTP_PORT == 587
    assert config.user is None
    assert config.password is None


def test_email_is_off_when_a_required_setting_is_missing():
    base = {
        "SMTP_HOST": "smtp.example.com",
        "SMTP_FROM": "fabops@example.com",
        "SMTP_TO": "ryan@example.com",
    }
    for key in base:
        env = {name: value for name, value in base.items() if name != key}
        assert notifications.resolve_email_config(env) is None, key


def test_half_a_login_turns_email_off():
    config = notifications.resolve_email_config(
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_FROM": "fabops@example.com",
            "SMTP_TO": "ryan@example.com",
            "SMTP_USER": "smtp-user",
        }
    )

    assert config is None


@pytest.mark.parametrize("port", ["smtp", "0", "70000"])
def test_a_bad_port_turns_email_off(port):
    config = notifications.resolve_email_config(
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": port,
            "SMTP_FROM": "fabops@example.com",
            "SMTP_TO": "ryan@example.com",
        }
    )

    assert config is None


def test_email_is_skipped_without_smtp_settings(monkeypatch):
    def no_connection(config):
        raise AssertionError("email should not open a connection when unset")

    monkeypatch.setattr(notifications, "_smtp_connection", no_connection)

    assert (
        notifications.send_email(
            "Ender 3", "stop", "high", "spaghetti", None, "stop the job"
        )
        is False
    )


def test_email_sends_with_smtp_settings(monkeypatch):
    _configure_smtp(monkeypatch)
    sent = []
    fake = FakeSMTP(sent)
    monkeypatch.setattr(notifications, "_smtp_connection", lambda config: fake)

    result = notifications.send_email(
        "Ender 3",
        "stop",
        "high",
        "spaghetti everywhere",
        "adhesion lost",
        "stop the job",
    )

    assert result is True
    assert len(sent) == 1
    login, message = sent[0]
    assert login == ("smtp-user", "smtp-pass")
    assert message["From"] == "fabops@example.com"
    assert message["To"] == "ryan@example.com"
    assert message["Subject"] == "FabOps alert: STOP on Ender 3"
    body = message.get_content()
    assert "Status: STOP (high)" in body
    assert "AI says: spaghetti everywhere" in body
    assert "Probable cause: adhesion lost" in body
    assert "Recommended: stop the job" in body


def test_smtp_failure_returns_false_instead_of_raising(monkeypatch):
    _configure_smtp(monkeypatch)
    fake = FakeSMTP([], fail_on="send")
    monkeypatch.setattr(notifications, "_smtp_connection", lambda config: fake)

    result = notifications.send_email(
        "Ender 3", "stop", "high", "spaghetti", None, "stop the job"
    )

    assert result is False


def test_a_newline_in_the_machine_name_does_not_raise(monkeypatch):
    _configure_smtp(monkeypatch)
    monkeypatch.setattr(
        notifications, "_smtp_connection", lambda config: FakeSMTP([])
    )

    result = notifications.send_email(
        "Ender\n3", "stop", "high", "spaghetti", None, "stop the job"
    )

    assert result is False


def test_send_alert_emails_when_twilio_is_off(monkeypatch):
    _configure_smtp(monkeypatch)
    sent = []
    monkeypatch.setattr(
        notifications, "_smtp_connection", lambda config: FakeSMTP(sent)
    )

    result = notifications.send_alert(
        machine_name="Ender 3",
        status="stop",
        severity="high",
        observation="spaghetti",
        probable_cause=None,
        recommended_action="stop the job",
    )

    assert result is True
    assert len(sent) == 1


def test_email_failure_does_not_stop_the_sms(monkeypatch):
    monkeypatch.setenv("TWILIO_PHONE_NUMBER", "+15550000000")
    monkeypatch.setenv("ALERT_PHONE_NUMBER", "+15551111111")
    sms = FakeSMSClient()
    monkeypatch.setattr(notifications, "_get_sms_client", lambda: sms)
    _configure_smtp(monkeypatch)
    monkeypatch.setattr(
        notifications, "_smtp_connection", lambda config: FakeSMTP([], fail_on="send")
    )

    result = notifications.send_alert(
        machine_name="Ender 3",
        status="warning",
        severity="medium",
        observation="stringing between walls",
        probable_cause="retraction settings",
        recommended_action="tune retraction",
    )

    assert result is True
    assert len(sms.messages.sent) == 1


def test_sms_body_is_unchanged(monkeypatch):
    monkeypatch.setenv("TWILIO_PHONE_NUMBER", "+15550000000")
    monkeypatch.setenv("ALERT_PHONE_NUMBER", "+15551111111")
    sms = FakeSMSClient()
    monkeypatch.setattr(notifications, "_get_sms_client", lambda: sms)

    notifications.send_alert(
        machine_name="Ender 3",
        status="warning",
        severity="medium",
        observation="stringing between walls",
        probable_cause="retraction settings",
        recommended_action="tune retraction",
    )

    assert sms.messages.sent[0]["body"] == (
        "FabOps Alert - Ender 3\n"
        "Status: WARNING (medium)\n"
        "AI says: stringing between walls\n"
        "Probable cause: retraction settings\n"
        "Recommended: tune retraction"
    )


def test_alert_returns_false_when_no_channel_is_configured():
    result = notifications.send_alert(
        machine_name="Ender 3",
        status="warning",
        severity="medium",
        observation="stringing",
        probable_cause=None,
        recommended_action="check it",
    )

    assert result is False
