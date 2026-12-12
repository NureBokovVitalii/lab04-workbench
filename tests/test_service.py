"""Сервіс без мережі: підмінні моделі, лексичні ембединги, тимчасові БД."""

import pytest

from app.nodes import context_query
from tests.fixtures import CODE


def test_review_uses_knowledge_base_context(service):
    events = []
    run = service.review_code(CODE, "find_user.py", on_event=events.append)
    assert run.rejected is None and run.findings == 3
    assert run.state["kb_context"].startswith("<fragment")
    assert "Конструювання/" in run.state["kb_context"]
    assert any(e["node"].startswith("retrieve_context") for e in events)
    assert '"startLine": 5' in run.sarif
    assert service.history.get(run.run_id)["stop_reason"] == "approved"


def test_context_query_mentions_imported_modules():
    assert context_query(CODE).endswith("модулі: sqlite3")
    assert "модулі" not in context_query("x = 1")


def test_invalid_code_rejected_without_llm(service):
    run = service.review_code("def broken(:\n    pass", "bad.py")
    assert run.rejected and "Запит відхилено" in run.rejected
    assert sum(run.result.llm_calls.values()) == 0
    with pytest.raises(ValueError):
        service.save_review(run, "Боков")


def test_ask_returns_verified_sources(service):
    answer = service.ask("Які зауваження треба виправити до злиття?")
    assert answer.invalid_citations == []
    assert any(s["label"].startswith("Правила рев'ю коду команди#") for s in answer.sources)
    assert answer.sources[0]["url"].startswith("obsidian://open?vault=kb-vault&file=")
    assert "(obsidian://open?vault=kb-vault" in answer.linked_text


def test_save_requires_reviewer(service):
    run = service.review_code(CODE, "find_user.py")
    with pytest.raises(ValueError):
        service.save_review(run, reviewer="  ")
    path = service.save_review(run, reviewer="Боков")
    assert path.parent.name == "Inbox" and 'approved_by: "Боков"' in path.read_text(encoding="utf-8")
    assert service.history.get(run.run_id)["saved_path"] == str(path)


def test_decode_upload():
    from workbench.service import WorkbenchService
    assert WorkbenchService.decode_upload("x = 1\n".encode("utf-8-sig")) == "x = 1\n"
    with pytest.raises(ValueError):
        WorkbenchService.decode_upload(b"\xff\xfe\x00")
