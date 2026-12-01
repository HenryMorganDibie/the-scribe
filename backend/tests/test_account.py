"""Unit coverage for account self-service that needs no database."""
import pytest
from pydantic import ValidationError

from app.api.routes import account
from app.core.config import settings
from app.main import app
from app.services import email


def test_reset_password_uses_signup_password_rules():
    with pytest.raises(ValidationError):
        account.ResetPasswordRequest(token="t" * 32, password="too-short")
    with pytest.raises(ValidationError):
        account.ResetPasswordRequest(token="t" * 32, password="é" * 37)  # 74 bytes: over bcrypt's limit
    account.ResetPasswordRequest(token="t" * 32, password="long-enough-password")


def test_forgot_password_normalizes_email():
    assert account.ForgotPasswordRequest(email="  Author@Example.COM ").email == "author@example.com"


def test_reset_email_contains_link_and_expiry():
    subject, text, html = account._reset_email("https://example.com/reset-password?token=abc")
    assert "https://example.com/reset-password?token=abc" in text
    assert 'href="https://example.com/reset-password?token=abc"' in html
    assert str(settings.PASSWORD_RESET_EXPIRE_MINUTES) in text


def test_account_routes_are_mounted():
    paths = {route.path for route in app.routes}
    assert {
        "/api/account/forgot-password",
        "/api/account/reset-password",
        "/api/account/export",
        "/api/account/delete",
    } <= paths


async def test_send_email_without_provider_does_not_raise(monkeypatch):
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")
    assert await email.send_email("a@example.com", "Subject", "Body") is False


async def test_send_email_posts_to_resend(monkeypatch):
    sent = {}

    class FakeResponse:
        status_code = 200
        text = "{}"

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, json, headers):
            sent.update(url=url, json=json, headers=headers)
            return FakeResponse()

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test")
    monkeypatch.setattr(email.httpx, "AsyncClient", FakeClient)
    assert await email.send_email("a@example.com", "Subject", "Body", "<p>Body</p>") is True
    assert sent["url"] == email.RESEND_URL
    assert sent["json"]["to"] == ["a@example.com"]
    assert sent["headers"]["Authorization"] == "Bearer re_test"
