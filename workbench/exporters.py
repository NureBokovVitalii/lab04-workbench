"""Артефакти етапу «4 Конструювання»: звіт рев'ю .md, коментарі SARIF .json, нотатка для сховища."""

import json
import re
from datetime import date
from pathlib import Path

from app.nodes import merged_findings, render_report, to_sarif


def report_md(state: dict) -> str:
    return render_report(state)


def sarif_json(state: dict, filename: str) -> str:
    """SARIF 2.1.0 – формат, який читають VS Code (SARIF Viewer) і GitHub code scanning."""
    return json.dumps(to_sarif(state, filename), ensure_ascii=False, indent=2)


def slugify(title: str) -> str:
    """Безпечне ім'я файла: літери (зокрема кирилиця), цифри, пробіли, дефіси, крапки."""
    cleaned = re.sub(r"[^\w\s.-]", "", title, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", cleaned)[:80] or "code-review"


def to_vault_note(state: dict, filename: str, run_id: str, reviewer: str) -> str:
    findings = merged_findings(state)
    rules = sorted({f["rule"] for f in findings})
    return (f"---\ntags: [code-review, generated, approved]\nsource: \"workbench run {run_id}\"\n"
            f"file: \"{filename}\"\napproved_by: \"{reviewer}\"\nupdated: {date.today().isoformat()}\n---\n"
            f"{render_report(state)}\n\n## Правила, порушені у файлі\n"
            + "\n".join(f"- {r}" for r in rules) + "\n\nПов'язано: [[Правила рев'ю коду команди]]\n")


def save_to_vault(vault: Path, note_text: str, title: str, folder: str = "Inbox") -> Path:
    """Пише нотатку лише в папку Inbox сховища і ніколи не перезаписує наявну."""
    target_dir = (vault / folder).resolve()
    if not target_dir.is_relative_to(vault.resolve()):
        raise ValueError("folder outside the vault")
    target_dir.mkdir(parents=True, exist_ok=True)
    base = slugify(title)
    path, n = target_dir / f"{base}.md", 2
    while path.exists():
        path, n = target_dir / f"{base} ({n}).md", n + 1
    path.write_text(note_text, encoding="utf-8")
    return path
