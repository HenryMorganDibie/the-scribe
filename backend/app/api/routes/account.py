"""Account self-service: password reset, data export, and account deletion."""
import json
import secrets
from datetime import date, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import _find_user_by_email
from app.core.config import settings
from app.core.security import clear_browser_session_cookie, get_current_user, hash_password, hash_session_secret
from app.db.session import get_db
from app.models import (
    BookEntry, Chapter, ChapterVersion, CompanionChatMessage, GenerationLog, PasswordResetToken,
    Project, Sermon, Testimony, User, UserSession, VoiceProfile, VoiceVersion, WritingDay,
)
from app.services.email import send_email
from app.services.security.rate_limits import consume_user_quota, enforce_auth_limit

router = APIRouter(prefix="/account", tags=["account"])

RESET_REQUESTED_MESSAGE = "If an account exists for that email, a reset link is on its way."


# ── Password reset ───────────────────────────────────────────────────────

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    # Same rules as signup.
    password: str = Field(min_length=15, max_length=64)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password is too long")
        return value


def _reset_email(link: str) -> tuple[str, str, str]:
    minutes = settings.PASSWORD_RESET_EXPIRE_MINUTES
    subject = "Reset your password for The Scribe"
    text = (
        "Someone asked to reset the password for your account on The Scribe.\n\n"
        f"Choose a new password here (the link works once, for {minutes} minutes):\n{link}\n\n"
        "If this wasn't you, you can ignore this email. Your password won't change."
    )
    html = (
        "<p>Someone asked to reset the password for your account on The Scribe.</p>"
        f'<p><a href="{link}">Choose a new password</a>. The link works once, for {minutes} minutes.</p>'
        "<p>If this wasn't you, you can ignore this email. Your password won't change.</p>"
    )
    return subject, text, html


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Email a single-use reset link. The response never says whether the account exists."""
    await enforce_auth_limit(
        db, request, "password_reset", subject=body.email,
        limit=settings.PASSWORD_RESET_RATE_LIMIT_ATTEMPTS,
        window_minutes=settings.PASSWORD_RESET_RATE_LIMIT_WINDOW_MINUTES,
    )
    user = await _find_user_by_email(db, body.email)
    if user is not None:
        now = datetime.utcnow()
        # Only the newest link works.
        await db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        token = secrets.token_urlsafe(32)
        db.add(PasswordResetToken(
            user_id=user.id,
            token_hash=hash_session_secret(token),
            expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        ))
        await db.commit()
        link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
        subject, text, html = _reset_email(link)
        # Sent after the response so timing doesn't reveal that the account exists.
        background_tasks.add_task(send_email, user.email, subject, text, html)
    return {"detail": RESET_REQUESTED_MESSAGE}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(body: ResetPasswordRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Set a new password from a reset link, and sign out every existing session."""
    await enforce_auth_limit(db, request, "password_reset_confirm")
    now = datetime.utcnow()
    reset = (await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_session_secret(body.token),
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
    )).scalar_one_or_none()
    if reset is None:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired. Please request a new one.")

    user = (await db.execute(select(User).where(User.id == reset.user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired. Please request a new one.")

    user.hashed_password = hash_password(body.password)
    reset.used_at = now
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await db.commit()


# ── Data export ──────────────────────────────────────────────────────────

# User-owned tables included in the export. Embeddings, sessions, rate-limit
# events and AI usage logs are internal and left out.
_EXPORT_TABLES = {
    "voice_profile": VoiceProfile,
    "voice_versions": VoiceVersion,
    "projects": Project,
    "chapters": Chapter,
    "chapter_versions": ChapterVersion,
    "book_entries": BookEntry,
    "writing_days": WritingDay,
    "testimonies": Testimony,
    "sermons": Sermon,
    "companion_chat_messages": CompanionChatMessage,
}


def _row_to_dict(row) -> dict:
    out = {}
    for column in row.__table__.columns:
        if isinstance(column.type, Vector):
            continue  # embeddings are derived data, not the author's
        value = getattr(row, column.key)
        if isinstance(value, (datetime, date)):
            value = value.isoformat()
        out[column.key] = value
    return out


@router.get("/export")
async def export_account_data(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Everything the author has put into The Scribe, as one JSON download."""
    await consume_user_quota(db, current_user.id, "data_export", settings.DATA_EXPORT_DAILY_LIMIT)
    data: dict = {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "account": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        },
    }
    for key, model in _EXPORT_TABLES.items():
        rows = (await db.execute(select(model).where(model.user_id == current_user.id))).scalars().all()
        data[key] = [_row_to_dict(r) for r in rows]
    data["voice_profile"] = data["voice_profile"][0] if data["voice_profile"] else None

    body = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    filename = f"the-scribe-export-{datetime.utcnow():%Y-%m-%d}.json"
    return Response(
        content=body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Account deletion ─────────────────────────────────────────────────────

class DeleteAccountRequest(BaseModel):
    # The author types their email to confirm. That works for Google accounts
    # too, which have no password they know.
    confirm_email: str = Field(min_length=3, max_length=320)


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    body: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permanently delete the account and everything in it."""
    if body.confirm_email.strip().lower() != current_user.email.strip().lower():
        raise HTTPException(status_code=400, detail="The email you typed doesn't match this account.")
    user_id = current_user.id
    # Every user-owned table cascades from users (migration 0012 added the
    # last one, generation_logs). Delete the logs explicitly too so this works
    # even on a database that hasn't run 0012 yet.
    await db.execute(delete(GenerationLog).where(GenerationLog.user_id == user_id))
    db.expunge(current_user)
    await db.execute(delete(User).where(User.id == user_id))
    await db.commit()
    clear_browser_session_cookie(response)
