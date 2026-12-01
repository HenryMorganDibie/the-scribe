"""Password reset, data export and account deletion against a real Postgres.

Skipped unless TEST_DATABASE_URL points at a DISPOSABLE database (see
test_delete_integration.py for how to start one). Runs the real migrations,
so it also verifies 0012 applies cleanly.
"""
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi import BackgroundTasks, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.routes import account
from app.core.config import normalize_db_url
from app.core.security import create_browser_session, hash_password, hash_session_secret, verify_password
from app.models import (
    BookEntry, Chapter, ChapterVersion, CompanionChatMessage, DocumentEmbedding, GenerationLog,
    PasswordResetToken, Project, SecurityEvent, Sermon, Testimony, User, UserSession, VoiceProfile,
    VoiceVersion, WritingDay,
)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL not set")

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def migrated_database():
    env = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR, env=env, check=True, capture_output=True,
    )


@pytest.fixture
async def db():
    engine = create_async_engine(
        normalize_db_url(TEST_DATABASE_URL),
        poolclass=NullPool,
        connect_args={"statement_cache_size": 0, "prepared_statement_cache_size": 0},
    )
    session = async_sessionmaker(engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


def _request() -> Request:
    # A fresh client IP per call keeps the per-IP rate limits out of the way.
    return Request({
        "type": "http", "method": "POST", "headers": [],
        "client": (f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}", 1234),
    })


async def _count(db, model, *conditions) -> int:
    return (await db.execute(select(func.count()).select_from(model).where(*conditions))).scalar_one()


async def _make_user(db, password: str = "original-password-123") -> User:
    user = User(email=f"{uuid.uuid4().hex}@example.com", hashed_password=hash_password(password), full_name="Author")
    db.add(user)
    await db.flush()
    db.add(VoiceProfile(user_id=user.id))
    await db.commit()
    return user


async def _seed_everything(db, user: User) -> None:
    """One row in every user-owned table."""
    project = Project(user_id=user.id, title="Grace Abounding")
    db.add(project)
    await db.flush()
    chapter = Chapter(project_id=project.id, user_id=user.id, title="Called", chapter_number=1, position=0, content="Text")
    db.add(chapter)
    await db.flush()
    sermon = Sermon(user_id=user.id, title="On Hope", source_type="text", status="complete", transcript="Hope.")
    db.add(sermon)
    await db.flush()
    db.add_all([
        GenerationLog(user_id=user.id, chapter_id=chapter.id, action="generate_chapter", model="test"),
        VoiceVersion(user_id=user.id, version_number=1, snapshot={}, trigger="edit_accepted", chapter_id=chapter.id),
        DocumentEmbedding(
            user_id=user.id, doc_type="chapter", source_id=chapter.id, project_id=project.id,
            content="chunk", embedding=[0.0] * 384,
        ),
        CompanionChatMessage(project_id=project.id, user_id=user.id, role="user", content="hi"),
        ChapterVersion(chapter_id=chapter.id, user_id=user.id, content="Old text", word_count=2, reason="manual"),
        BookEntry(project_id=project.id, user_id=user.id, kind="character", title="Ruth"),
        WritingDay(project_id=project.id, user_id=user.id, day=datetime.utcnow().date(), words_added=100),
        Testimony(user_id=user.id, title="Healing", story="A story."),
        SecurityEvent(action="ai_generation", user_id=user.id),
    ])
    await db.commit()
    await create_browser_session(db, user.id)


def _link_token(tasks: BackgroundTasks) -> str:
    assert len(tasks.tasks) == 1
    _to, _subject, text, _html = tasks.tasks[0].args
    link = next(line for line in text.splitlines() if "/reset-password?token=" in line)
    return link.split("token=", 1)[1]


async def test_password_reset_round_trip(db):
    user = await _make_user(db)
    await create_browser_session(db, user.id)

    tasks = BackgroundTasks()
    await account.forgot_password(account.ForgotPasswordRequest(email=user.email.upper()), _request(), tasks, db=db)
    token = _link_token(tasks)

    new_password = "a-brand-new-password-456"
    await account.reset_password(account.ResetPasswordRequest(token=token, password=new_password), _request(), db=db)

    await db.refresh(user)
    assert verify_password(new_password, user.hashed_password)
    # Every existing session is signed out.
    assert await _count(db, UserSession, UserSession.user_id == user.id, UserSession.revoked_at.is_(None)) == 0
    # The link only works once.
    with pytest.raises(HTTPException) as exc:
        await account.reset_password(account.ResetPasswordRequest(token=token, password="yet-another-password-789"), _request(), db=db)
    assert exc.value.status_code == 400


async def test_forgot_password_is_silent_for_unknown_email(db):
    tasks = BackgroundTasks()
    result = await account.forgot_password(
        account.ForgotPasswordRequest(email=f"{uuid.uuid4().hex}@example.com"), _request(), tasks, db=db,
    )
    assert result == {"detail": account.RESET_REQUESTED_MESSAGE}
    assert tasks.tasks == []


async def test_only_the_newest_reset_link_works(db):
    user = await _make_user(db)
    first, second = BackgroundTasks(), BackgroundTasks()
    await account.forgot_password(account.ForgotPasswordRequest(email=user.email), _request(), first, db=db)
    await account.forgot_password(account.ForgotPasswordRequest(email=user.email), _request(), second, db=db)

    with pytest.raises(HTTPException):
        await account.reset_password(
            account.ResetPasswordRequest(token=_link_token(first), password="a-brand-new-password-456"), _request(), db=db,
        )
    await account.reset_password(
        account.ResetPasswordRequest(token=_link_token(second), password="a-brand-new-password-456"), _request(), db=db,
    )


async def test_expired_reset_link_is_rejected(db):
    user = await _make_user(db)
    token = "expired-token-" + uuid.uuid4().hex
    db.add(PasswordResetToken(
        user_id=user.id, token_hash=hash_session_secret(token),
        expires_at=datetime.utcnow() - timedelta(minutes=1),
    ))
    await db.commit()
    with pytest.raises(HTTPException) as exc:
        await account.reset_password(account.ResetPasswordRequest(token=token, password="a-brand-new-password-456"), _request(), db=db)
    assert exc.value.status_code == 400


async def test_export_contains_the_authors_work_and_no_secrets(db):
    user = await _make_user(db)
    await _seed_everything(db, user)

    response = await account.export_account_data(current_user=user, db=db)
    data = json.loads(response.body)

    assert data["account"]["email"] == user.email
    assert data["projects"][0]["title"] == "Grace Abounding"
    assert data["chapters"][0]["content"] == "Text"
    assert data["sermons"][0]["transcript"] == "Hope."
    assert data["voice_profile"]["user_id"] == user.id
    raw = response.body.decode()
    assert user.hashed_password not in raw
    assert "token_hash" not in raw
    assert "attachment" in response.headers["content-disposition"]


async def test_delete_account_removes_everything(db):
    user = await _make_user(db)
    other = await _make_user(db)
    await _seed_everything(db, user)
    await _seed_everything(db, other)
    db.add(PasswordResetToken(user_id=user.id, token_hash=uuid.uuid4().hex, expires_at=datetime.utcnow()))
    await db.commit()
    user_id = user.id

    response = Response()
    await account.delete_account(
        account.DeleteAccountRequest(confirm_email=f"  {user.email.upper()} "), response, current_user=user, db=db,
    )

    for model in (
        User, VoiceProfile, Project, Chapter, Sermon, GenerationLog, VoiceVersion, DocumentEmbedding,
        CompanionChatMessage, ChapterVersion, BookEntry, WritingDay, Testimony, SecurityEvent,
        UserSession, PasswordResetToken,
    ):
        column = model.id if model is User else model.user_id
        assert await _count(db, model, column == user_id) == 0, model.__name__
    # Someone else's data is untouched.
    assert await _count(db, Project, Project.user_id == other.id) == 1
    assert await _count(db, GenerationLog, GenerationLog.user_id == other.id) == 1
    assert "scribe_session=" in response.headers["set-cookie"]


async def test_delete_account_requires_matching_email(db):
    user = await _make_user(db)
    with pytest.raises(HTTPException) as exc:
        await account.delete_account(
            account.DeleteAccountRequest(confirm_email="someone-else@example.com"), Response(), current_user=user, db=db,
        )
    assert exc.value.status_code == 400
    assert await _count(db, User, User.id == user.id) == 1


async def test_old_security_data_is_pruned(db, monkeypatch):
    from app.services import jobs

    monkeypatch.setattr(jobs, "AsyncSessionLocal", async_sessionmaker(db.bind, expire_on_commit=False))
    user = await _make_user(db)
    now = datetime.utcnow()
    old, recent = now - timedelta(days=31), now - timedelta(days=1)
    db.add_all([
        SecurityEvent(action="login", user_id=user.id, created_at=old),
        SecurityEvent(action="login", user_id=user.id, created_at=recent),
        UserSession(user_id=user.id, token_hash=uuid.uuid4().hex, csrf_token_hash="x", expires_at=old),
        UserSession(user_id=user.id, token_hash=uuid.uuid4().hex, csrf_token_hash="x", expires_at=now + timedelta(days=1)),
        PasswordResetToken(user_id=user.id, token_hash=uuid.uuid4().hex, expires_at=now - timedelta(days=2)),
        PasswordResetToken(user_id=user.id, token_hash=uuid.uuid4().hex, expires_at=now + timedelta(minutes=30)),
    ])
    await db.commit()

    await jobs.prune_security_data(now)

    assert await _count(db, SecurityEvent, SecurityEvent.user_id == user.id) == 1
    assert await _count(db, UserSession, UserSession.user_id == user.id) == 1
    assert await _count(db, PasswordResetToken, PasswordResetToken.user_id == user.id) == 1
