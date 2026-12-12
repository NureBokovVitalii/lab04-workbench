"""Готові відповіді агентів для тестів (вхідний код має 7 рядків)."""

CODE = """import sqlite3

def find_user(conn, name):
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE name = '%s'" % name)
    rows = cur.fetchall()
    return rows[0]
"""

STYLE = {
    "findings": [
        {
            "line": 3,
            "severity": "minor",
            "rule": "PEP257-D103",
            "message": "Немає docstring.",
            "suggestion": "Додати docstring.",
        }
    ]
}
BUGS = {
    "findings": [
        {
            "line": 7,
            "severity": "major",
            "rule": "BUG-INDEX",
            "message": "IndexError, якщо рядків немає.",
            "suggestion": "Повертати None для порожнього результату.",
        }
    ]
}
SEC = {
    "findings": [
        {
            "line": 5,
            "severity": "critical",
            "rule": "CWE-89",
            "message": "SQL-ін'єкція через %.",
            "suggestion": "cur.execute('... WHERE name = ?', (name,))",
        }
    ]
}
BAD_SEC = {
    "findings": [
        {
            "line": 42,
            "severity": "critical",
            "rule": "CWE-89",
            "message": "вигаданий рядок",
            "suggestion": "-",
        }
    ]
}


def lead(decision="APPROVE", comments=()):
    return {
        "decision": decision,
        "summary": "Критична SQL-ін'єкція в рядку 5.",
        "findings": [
            {**SEC["findings"][0], "source": "security", "priority": 1},
            {**BUGS["findings"][0], "source": "bug", "priority": 1},
            {**STYLE["findings"][0], "source": "style", "priority": 3},
        ],
        "comments": list(comments),
    }


M_STYLE, M_BUG, M_SEC, M_LEAD = (
    "Python style reviewer",
    "bug hunter",
    "application security reviewer",
    "lead reviewer",
)
