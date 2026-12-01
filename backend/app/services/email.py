"""Transactional email via Resend's HTTP API.

With no RESEND_API_KEY configured (local development), the message is logged
instead of sent so the reset link can be copied from the server log.
Sending never raises: callers run it as a background task after the response,
and a failed send must not reveal whether an account exists.
"""
import httpx
import structlog

from app.core.config import settings

logger = structlog.get_logger()

RESEND_URL = "https://api.resend.com/emails"


async def send_email(to: str, subject: str, text: str, html: str | None = None) -> bool:
    if not settings.RESEND_API_KEY:
        if settings.ENVIRONMENT == "production":
            logger.error("email_not_sent_no_provider", subject=subject)
        else:
            # Development only: print the body so the link can be used locally.
            print(f"[EMAIL to {to}] {subject}\n{text}", flush=True)
        return False

    payload = {"from": settings.EMAIL_FROM, "to": [to], "subject": subject, "text": text}
    if html:
        payload["html"] = html
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                RESEND_URL,
                json=payload,
                headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
            )
        if response.status_code >= 400:
            logger.error("email_send_failed", status=response.status_code, body=response.text[:500])
            return False
        return True
    except httpx.HTTPError as exc:
        logger.error("email_send_failed", error=str(exc))
        return False
