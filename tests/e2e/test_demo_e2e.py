"""Наскрізний тест Playwright для демонстраційного режиму (просунуто).

Потрібен запущений демонстраційний режим:
    PYTHONPATH=. uv run streamlit run tests/demo_app.py --server.port 8514
Запуск тесту: E2E_URL=http://localhost:8514 uv run pytest tests/e2e -q
"""

import os
import re

import pytest

URL = os.getenv("E2E_URL")
pytestmark = pytest.mark.skipif(not URL, reason="E2E_URL не задано: демонстраційний режим не запущено")

CODE = "import sqlite3\n\ndef find_user(conn, name):\n    cur = conn.cursor()\n" \
       "    cur.execute(\"SELECT * FROM users WHERE name = '%s'\" % name)\n    rows = cur.fetchall()\n    return rows[0]\n"


def test_demo_question_review_and_save():
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle")
        page.get_by_placeholder(re.compile("Запитайте")).fill("Які зауваження треба виправити до злиття?")
        page.keyboard.press("Enter")
        expect(page.get_by_text("Фрагменти, знайдені агентом")).to_be_visible(timeout=60000)
        page.get_by_role("tab", name="Рев'ю коду").click()
        page.get_by_placeholder("def find_user(name): ...").fill(CODE)
        page.get_by_role("button", name="Запустити рев'ю").click()
        expect(page.get_by_text("Зауваження за пріоритетом")).to_be_visible(timeout=60000)
        save = page.get_by_role("button", name="Зберегти в Obsidian (Inbox)")
        expect(save).to_be_disabled()
        page.get_by_label("Ваше ім'я").fill("Тест")
        page.get_by_text("Я перевірив зауваження").click()
        save.click()
        expect(page.get_by_text("Збережено")).to_be_visible(timeout=30000)
        browser.close()
