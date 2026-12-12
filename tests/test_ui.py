"""Тести інтерфейсу Streamlit без браузера (streamlit.testing.v1.AppTest)."""

from streamlit.testing.v1 import AppTest

from tests.conftest import make_service
from tests.fixtures import CODE

APP = "../streamlit_app.py"


def start(service) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=90)
    at.session_state["service"] = service          # підмінний сервіс замість Gemini
    return at.run()


def test_three_tabs_and_no_errors(service):
    at = start(service)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Питання до бази знань", "Рев'ю коду", "Історія і метрики"]


def test_chat_answer_with_sources(service):
    at = start(service)
    at.chat_input[0].set_value("Які зауваження треба виправити до злиття?").run()
    text = [m for m in at.chat_message if m.name == "assistant"][-1].markdown[0].value
    assert "(obsidian://open?vault=kb-vault" in text and "Фрагменти, знайдені агентом" in text


def test_review_run_and_human_approval(service):
    at = start(service)
    at.text_area[0].input(CODE)
    at.button[0].click().run()                     # кнопка форми «Запустити рев'ю»
    assert not at.exception
    assert any("Зауваження за пріоритетом" in md.value for md in at.markdown)
    save = next(b for b in at.button if b.label == "Зберегти в Obsidian (Inbox)")
    assert save.disabled                           # без підтвердження зберегти не можна
    at.text_input[0].input("Боков")
    at.checkbox[0].check().run()
    next(b for b in at.button if b.label == "Зберегти в Obsidian (Inbox)").click().run()
    assert any("Збережено" in s.value for s in at.success)
    assert list((service.vault / "Inbox").glob("*.md"))


def test_history_tab_shows_runs(service):
    service.review_code(CODE, "find_user.py")
    at = start(service)
    assert at.metric[0].value == "1"


def test_missing_key_disables_model_actions(kb_tools, vault, tmp_path):
    at = start(make_service(kb_tools, vault, tmp_path / "h.db", model_ready=False))
    assert "GEMINI_API_KEY не задано" in at.warning[0].value
    assert at.chat_input[0].disabled
    assert at.button[0].disabled


def test_missing_configuration_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT", str(tmp_path / "no-such-vault"))
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    assert "Не вдалося запустити сервіс" in at.error[0].value
