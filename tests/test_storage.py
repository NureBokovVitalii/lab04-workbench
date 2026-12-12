import sqlite3

import pytest

from workbench.storage import HistoryStore


def test_add_rate_summary(tmp_path):
    h = HistoryStore(tmp_path / "h.db")
    a = h.add("review", "x.py", "report", 4, 1000, 12.5, "approved", 3)
    b = h.add("ask", "питання", "відповідь", 2, 300, 3.5)
    h.rate(a, 1)
    h.rate(b, 0)
    h.mark_saved(a, "Inbox/x.md")
    s = h.summary()
    assert s["runs"] == 2 and s["avg_calls"] == 3 and s["positive_share"] == 0.5 and s["saved"] == 1
    assert h.get(a)["findings"] == 3 and len(h.list()) == 2


def test_check_constraints(tmp_path):
    h = HistoryStore(tmp_path / "h.db")
    with pytest.raises(sqlite3.IntegrityError):
        h.add("team", "x", "y", 1, 1, 1.0)          # недопустимий тип запуску
    run = h.add("ask", "x", "y", 1, 1, 1.0)
    with pytest.raises(sqlite3.IntegrityError):
        h.rate(run, 5)
