"""Команда рев'ю коду ЛР 3 + вузол контексту з бази знань ЛР 2."""

import os
from collections.abc import Callable

from dotenv import load_dotenv
from google.adk import Context, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import context_query, dispatch, gate, intake, line_check, publish, reject

load_dotenv()  # .env читаємо до MODEL, інакше GEMINI_MODEL з .env ігнорується
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

KbSearch = Callable[[str], str]


def build_workflow(model: BaseLlm | str, kb_search: KbSearch | None = None) -> Workflow:
    a = build_agents(model)
    reviews = JoinNode(name="reviews")      # чекає на всі три паралельні гілки

    def retrieve_context(ctx: Context, node_input):
        """Детермінований RAG-крок: правила команди з бази знань для рецензентів."""
        query = context_query(ctx.state.get("code", ""))
        ctx.state["kb_query"] = query
        ctx.state["kb_context"] = kb_search(query) if kb_search else "NOT_FOUND: no knowledge base"
        return node_input

    return Workflow(
        name="code_review_team",
        max_concurrency=3,
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, dispatch),
            (dispatch, (a["style"], a["bugs"], a["security"])),
            (a["style"], reviews),
            (a["bugs"], reviews),
            (a["security"], reviews),
            (reviews, line_check),
            (line_check, {"ok": a["lead"], "fix": dispatch}),
            (a["lead"], gate),
            (gate, {"revise": dispatch, "publish": publish}),
        ],
    )


def gemini() -> Gemini:
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
