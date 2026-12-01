"""CPU-heavy parsing and rendering must run off the event loop, or one large
upload/export stalls every other request on the server."""
import threading
from types import SimpleNamespace

from app.api.routes import export as export_routes
from app.services.ingestion import pipeline


def _recorder(result):
    threads = []

    def work(*args, **kwargs):
        threads.append(threading.get_ident())
        return result

    return work, threads


async def test_export_renders_the_manuscript_in_a_worker_thread(monkeypatch):
    render, threads = _recorder(b"docx-bytes")
    monkeypatch.setattr(export_routes, "create_manuscript_docx", render)

    async def owned_chapter(*args, **kwargs):
        return SimpleNamespace(project_id="p", chapter_number=1, title="One", content="<p>Hi</p>")

    async def owned_project(*args, **kwargs):
        return SimpleNamespace(title="Book")

    monkeypatch.setattr(export_routes, "get_owned_chapter", owned_chapter)
    monkeypatch.setattr(export_routes, "get_owned_project", owned_project)

    user = SimpleNamespace(id="u", full_name="Author", email="a@example.com")
    response = await export_routes.export_chapter("c", "docx", current_user=user, db=None)

    assert response.body == b"docx-bytes"
    assert threads and threads[0] != threading.get_ident()


class _FakeSession:
    def __init__(self, sermon):
        self._sermon = sermon

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, *args, **kwargs):
        return SimpleNamespace(scalar_one_or_none=lambda: self._sermon)

    async def commit(self):
        pass

    async def rollback(self):
        pass


async def test_source_text_is_extracted_in_a_worker_thread(monkeypatch):
    sermon = SimpleNamespace(id="s", user_id="u", status="pending")
    monkeypatch.setattr(pipeline, "AsyncSessionLocal", lambda: _FakeSession(sermon))
    extract, threads = _recorder("")  # empty text stops the pipeline right after extraction
    monkeypatch.setattr(pipeline, "extract_text", extract)

    await pipeline.process_sermon("s", "pdf", file_bytes=b"%PDF-1.4")

    assert threads and threads[0] != threading.get_ident()
