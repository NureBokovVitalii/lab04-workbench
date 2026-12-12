"""Сервісний шар: усе, що вміє робоче місце розробника, без залежності від інтерфейсу."""

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from app.nodes import merged_findings

from .exporters import report_md, sarif_json, save_to_vault, to_vault_note
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")
MAX_CODE_BYTES = 100_000


@dataclass
class Answer:
    run_id: str
    text: str
    sources: list[dict]           # [{"label": "Note#Heading", "path": "...", "url": "obsidian://..."}]
    invalid_citations: list[str]
    result: RunResult

    @property
    def linked_text(self) -> str:
        """[[Нотатка#Розділ]] у відповіді -> посилання, що відкриває нотатку в Obsidian."""
        urls = {s["label"]: s["url"] for s in self.sources}
        return CITATION.sub(
            lambda m: f"[{m.group(1)}]({urls[m.group(1)]})" if m.group(1) in urls else m.group(0), self.text)


@dataclass
class ReviewRun:
    run_id: str
    filename: str
    state: dict
    report: str
    sarif: str
    findings: int
    rejected: str | None
    result: RunResult


class WorkbenchService:
    def __init__(self, team_agent, kb_agent, history: HistoryStore, vault: Path | None = None,
                 vault_name: str = "", model_ready: bool = True):
        self.team_agent, self.kb_agent = team_agent, kb_agent
        self.history, self.vault, self.vault_name = history, vault, vault_name
        self.model_ready = model_ready      # False – немає ключа Gemini: запуски моделі вимкнено в інтерфейсі

    def obsidian_url(self, path: str) -> str:
        """URI, що відкриває нотатку в застосунку Obsidian."""
        return f"obsidian://open?vault={quote(self.vault_name)}&file={quote(path)}"

    # UC1 ---------------------------------------------------------------
    def ask(self, question: str, on_event: OnEvent | None = None) -> Answer:
        result = run_agent(self.kb_agent, question, on_event)
        found = {}
        for output in result.tool_outputs:
            for label, path in SOURCE.findall(output):
                found[label] = path
        cited = CITATION.findall(result.final_text)
        known_notes = {label.split("#")[0] for label in found}
        invalid = sorted({c for c in cited if c not in found and c.split("#")[0] not in known_notes})
        sources = [{"label": label, "path": path, "url": self.obsidian_url(path)} for label, path in found.items()]
        run_id = self.history.add("ask", question, result.final_text, sum(result.llm_calls.values()),
                                  result.tokens, result.seconds, details={"sources": list(found), "invalid": invalid})
        return Answer(run_id, result.final_text, sources, invalid, result)

    # UC2 + UC3 ---------------------------------------------------------
    @staticmethod
    def decode_upload(data: bytes) -> str:
        """Вміст завантаженого файла .py: UTF-8 (з BOM або без), не більше MAX_CODE_BYTES."""
        if len(data) > MAX_CODE_BYTES:
            raise ValueError(f"файл більший за {MAX_CODE_BYTES // 1000} КБ")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("файл не в кодуванні UTF-8") from exc

    def review_code(self, code: str, filename: str = "input.py", on_event: OnEvent | None = None) -> ReviewRun:
        result = run_agent(self.team_agent, code, on_event)
        state = result.state
        rejected = None if state.get("code") else (result.final_text or "запит відхилено")
        report = state.get("report") or (report_md(state) if not rejected else result.final_text)
        findings = len(merged_findings(state)) if not rejected else 0
        run_id = self.history.add("review", f"{filename}: {code[:200]}", report, sum(result.llm_calls.values()),
                                  result.tokens, result.seconds, state.get("stop_reason", "rejected" if rejected else ""),
                                  findings, details={"rounds": state.get("rounds"), "llm_calls": result.llm_calls,
                                                     "kb_query": state.get("kb_query")})
        sarif = sarif_json(state, filename) if not rejected else ""
        return ReviewRun(run_id, filename, state, report, sarif, findings, rejected, result)

    # UC4 ---------------------------------------------------------------
    def save_review(self, run: ReviewRun, reviewer: str) -> Path:
        """Людина підтвердила звіт: він стає нотаткою бази знань (лише Inbox, без перезапису)."""
        if not self.vault:
            raise RuntimeError("vault is not configured")
        if not reviewer.strip():
            raise ValueError("reviewer name is required")
        if run.rejected:
            raise ValueError("rejected run cannot be saved")
        note = to_vault_note(run.state, run.filename, run.run_id, reviewer.strip())
        path = save_to_vault(self.vault, note, f"Рев'ю {run.filename}")
        self.history.mark_saved(run.run_id, str(path))
        return path

    # UC5 ---------------------------------------------------------------
    def rate(self, run_id: str, positive: bool) -> None:
        self.history.rate(run_id, int(positive))


def build_service() -> WorkbenchService:
    """Робоча конфігурація з .env: Gemini, Chroma, сховище Obsidian, SQLite."""
    import os

    from dotenv import load_dotenv

    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.tools import build_tools

    load_dotenv()
    ready = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    tools = build_tools()                    # без сховища або індексу – виняток для інтерфейсу
    team = build_workflow(gemini(), kb_search=tools.search_knowledge)
    assistant = build_kb_assistant(gemini(), tools)
    history = HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db"))
    return WorkbenchService(team, assistant, history, tools.vault, os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name),
                            model_ready=ready)
