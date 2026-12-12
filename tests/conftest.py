"""Фікстури: база знань на тестовому сховищі і сервіс із підмінними моделями (без мережі)."""

import shutil
from pathlib import Path

import chromadb
import pytest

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

ANSWER = "Зауваження пріоритету 1 треба виправити до злиття [[Правила рев'ю коду команди#Пріоритети зауважень]]."


@pytest.fixture
def vault(tmp_path) -> Path:
    target = tmp_path / "vault"
    shutil.copytree(Path(__file__).parent / "vault", target)
    return target


@pytest.fixture
def kb_tools(vault, tmp_path) -> KnowledgeTools:
    store = KnowledgeStore(HashEmbedder(), "test_kb", client=chromadb.PersistentClient(path=str(tmp_path / "chroma")))
    index_vault(vault, store)
    return KnowledgeTools(store, vault, top_k=3, max_distance=0.95)


def make_service(kb_tools, vault, db: Path, model_ready: bool = True) -> WorkbenchService:
    team_model = ScriptedLlm(model="scripted", script={M_STYLE: [STYLE], M_BUG: [BUGS], M_SEC: [SEC],
                                                       M_LEAD: [lead()]})
    kb_model = ToolCallingLlm(model="scripted", calls=[("search_knowledge", {"query": "пріоритети зауважень рев'ю"})],
                              answer=ANSWER)
    return WorkbenchService(team_agent=build_workflow(team_model, kb_search=kb_tools.search_knowledge),
                            kb_agent=build_kb_assistant(kb_model, kb_tools), history=HistoryStore(db),
                            vault=vault, vault_name="kb-vault", model_ready=model_ready)


@pytest.fixture
def service(kb_tools, vault, tmp_path) -> WorkbenchService:
    return make_service(kb_tools, vault, tmp_path / "history.db")
