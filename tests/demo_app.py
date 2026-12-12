"""Демонстраційний режим без ключа API: підмінні моделі й лексичні ембединги.

Запуск: PYTHONPATH=. uv run streamlit run tests/demo_app.py
Відповіді в цьому режимі задано сценарієм (не модель) – для навчання і юзабіліті-оцінювання.
"""

import shutil
import tempfile
from pathlib import Path

import chromadb
import streamlit as st

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.fixtures import BUGS, M_BUG, M_LEAD, M_SEC, M_STYLE, SEC, STYLE, lead
from tests.scripted import ScriptedLlm, ToolCallingLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore

ROOT = Path(__file__).resolve().parents[1]


@st.cache_resource
def demo_service() -> WorkbenchService:
    tmp = Path(tempfile.mkdtemp())
    vault = tmp / "kb-vault"
    shutil.copytree(ROOT / "tests" / "vault", vault)
    store = KnowledgeStore(HashEmbedder(), "demo_kb", client=chromadb.PersistentClient(path=str(tmp / "chroma")))
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=3, max_distance=0.95)
    team = ScriptedLlm(model="demo", script={M_STYLE: [STYLE], M_BUG: [BUGS], M_SEC: [SEC], M_LEAD: [lead()]})

    class DemoKb(ToolCallingLlm):
        async def generate_content_async(self, llm_request, stream=False):
            if not self.calls and not llm_request.contents[-1].parts[0].function_response:
                self.calls = [("search_knowledge", {"query": "пріоритети зауважень рев'ю"})]
            async for r in super().generate_content_async(llm_request, stream):
                yield r

    kb_model = DemoKb(model="demo", answer=("[Демонстраційний режим] Зауваження пріоритету 1 виправляють до злиття "
                                            "[[Правила рев'ю коду команди#Пріоритети зауважень]]."))
    return WorkbenchService(build_workflow(team, kb_search=tools.search_knowledge), build_kb_assistant(kb_model, tools),
                            HistoryStore(tmp / "history.db"), vault, "kb-vault")


st.session_state.setdefault("service", demo_service())
exec((ROOT / "streamlit_app.py").read_text(encoding="utf-8"))
