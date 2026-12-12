"""Детерміновані вузли графа рев'ю коду: перевірки і маршрутизація без LLM."""

import ast

from google.adk import Context, Event

MAX_ROUNDS = (
    3  # раунди рецензування: перший + до двох повторних (після line_check або REVISE)
)
MAX_CODE_LINES = 400
MIN_CODE_CHARS = 10
REVIEWERS = {
    "style_reviewer": "style",
    "bug_hunter": "bug",
    "security_reviewer": "security",
}
STATE_KEYS = {"style": "style_review", "bug": "bug_review", "security": "sec_review"}
SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2}


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def strip_fences(text: str) -> str:
    """Прибирає ```python ... ```, якщо користувач вставив код у блоці Markdown."""
    lines = text.strip().splitlines()
    if lines and lines[0].lstrip().startswith("```"):
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
    return "\n".join(lines)


def number_code(code: str) -> str:
    """'1: import os' ... – номери рядків, на які посилаються рецензенти."""
    return "\n".join(f"{i}: {line}" for i, line in enumerate(code.splitlines(), 1))


def validate_code(code: str) -> str | None:
    """Повертає причину відхилення або None, якщо код придатний для рев'ю."""
    if len(code.strip()) < MIN_CODE_CHARS:
        return "Надішліть фрагмент коду Python (щонайменше один рядок коду)."
    n = len(code.splitlines())
    if n > MAX_CODE_LINES:
        return f"Код містить {n} рядків; ліміт {MAX_CODE_LINES}. Надішліть менший фрагмент."
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return (
            f"Це не синтаксично коректний код Python (рядок {exc.lineno}: {exc.msg})."
        )
    return None


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє вхідний код і готує стан: нумерація рядків, лічильники."""
    code = strip_fences(as_text(node_input))
    ctx.state["rounds"] = 0
    ctx.state["feedback"] = ""
    ctx.state["dropped"] = []
    reason = validate_code(code)
    if reason:
        return Event(route="reject", output=reason)
    ctx.state["code"] = code
    ctx.state["line_count"] = len(code.splitlines())
    ctx.state["code_numbered"] = number_code(code)
    return Event(route="ok", output=ctx.state["code_numbered"])


KB_BASE_QUERY = "Правила рев'ю коду Python команди: стиль PEP 8, обробка помилок, безпечне кодування"


def context_query(code: str) -> str:
    """Запит до бази знань: загальні правила рев'ю + модулі, які імпортує код (sqlite3, subprocess ...)."""
    modules: list[str] = []
    try:
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, ast.Import):
                modules += [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.append(node.module.split(".")[0])
    except SyntaxError:
        pass
    extra = ", ".join(sorted(set(modules)))
    return KB_BASE_QUERY + (f"; модулі: {extra}" if extra else "")


def dispatch(ctx: Context, node_input) -> Event:
    """Початок раунду рецензування: лічильник раундів перед паралельним розгалуженням."""
    ctx.state["rounds"] = ctx.state.get("rounds", 0) + 1
    return Event(output=ctx.state["code_numbered"])


def invalid_lines(findings: list[dict], line_count: int) -> list[dict]:
    """Зауваження, номер рядка яких не існує у вхідному коді."""
    return [
        f
        for f in findings
        if not isinstance(f.get("line"), int) or not 1 <= f["line"] <= line_count
    ]


def line_check(ctx: Context, node_input) -> Event:
    """Обов'язкова перевірка варіанта: кожне зауваження має номер рядка, що існує у вхідному коді.

    Якщо є хибні номери і раунди ще не вичерпано – рецензенти переглядають код повторно
    (без витрат на lead_reviewer); на останньому раунді хибні зауваження відкидаються.
    """
    n = ctx.state.get("line_count", 0)
    bad = []
    for name, output in (node_input or {}).items():
        source = REVIEWERS.get(name, name)
        for f in invalid_lines((output or {}).get("findings", []), n):
            bad.append({"source": source, **f})
    if bad and ctx.state.get("rounds", 0) < MAX_ROUNDS:
        ctx.state["feedback"] = (
            "Номери рядків не існують у коді (рядків "
            + str(n)
            + "): "
            + "; ".join(f"{b['source']} line {b.get('line')}" for b in bad)
            + ". Прив'яжи кожне зауваження до наявного рядка."
        )
        return Event(route="fix", output=bad)
    for key in STATE_KEYS.values():  # відкидаємо хибні зауваження
        review = dict(ctx.state.get(key) or {"findings": []})
        review["findings"] = [
            f for f in review.get("findings", []) if f not in invalid_lines([f], n)
        ]
        ctx.state[key] = review
    ctx.state["dropped"] = list(ctx.state.get("dropped", [])) + bad
    return Event(route="ok", output=node_input)


def gate(ctx: Context, node_input) -> Event:
    """Рішення lead_reviewer + ліміт раундів -> куди йти далі; хибні рядки в зведенні відкидаються."""
    lead = dict(node_input or {})
    n = ctx.state.get("line_count", 0)
    bad = invalid_lines(lead.get("findings", []), n)
    if bad:
        lead["findings"] = [f for f in lead["findings"] if f not in bad]
        ctx.state["dropped"] = list(ctx.state.get("dropped", [])) + [
            {"source": "lead", **b} for b in bad
        ]
        ctx.state["lead_review"] = lead
    if lead.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=lead)
    if ctx.state.get("rounds", 0) >= MAX_ROUNDS:
        ctx.state["stop_reason"] = "max_rounds"
        return Event(route="publish", output=lead)
    ctx.state["feedback"] = "; ".join(lead.get("comments", []))
    return Event(route="revise", output=lead)


def merged_findings(state: dict) -> list[dict]:
    """Зведені зауваження lead_reviewer (або об'єднання рецензій, якщо зведення немає)."""
    lead = state.get("lead_review") or {}
    if lead.get("findings"):
        items = lead["findings"]
    else:
        items = [
            {"source": s, "priority": 2, **f}
            for s, k in STATE_KEYS.items()
            for f in (state.get(k) or {}).get("findings", [])
        ]
    return sorted(
        items,
        key=lambda f: (
            f.get("priority", 2),
            SEVERITY_ORDER.get(f.get("severity"), 3),
            f.get("line", 0),
        ),
    )


def render_report(state: dict) -> str:
    """Підсумковий Markdown-звіт рев'ю зі стану сесії."""
    lead = state.get("lead_review") or {}
    code_lines = (state.get("code") or "").splitlines()
    findings = merged_findings(state)
    counts = {
        s: sum(1 for f in findings if f.get("severity") == s)
        for s in ("critical", "major", "minor")
    }
    lines = [
        "# Звіт рев'ю коду Python",
        "",
        f"Рядків коду: {state.get('line_count', len(code_lines))}; зауважень: {len(findings)} "
        f"(critical {counts['critical']}, major {counts['major']}, minor {counts['minor']}).",
        "",
    ]
    if lead.get("summary"):
        lines += ["## Підсумок", lead["summary"], ""]
    lines += [
        "## Зауваження за пріоритетом",
        "",
        "| Пріоритет | Рядок | Серйозність | Джерело | Правило | Опис | Виправлення |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in findings:
        lines.append(
            f"| {f.get('priority', 2)} | {f['line']} | {f['severity']} | {f.get('source', '')} | "
            f"{f['rule']} | {f['message']} | {f['suggestion']} |"
        )
    lines += [
        "",
        "## Рішення",
        f"{lead.get('decision', '?')} після {state.get('rounds', 0)} раундів рецензування "
        f"(причина зупинки: {state.get('stop_reason', '?')}).",
    ]
    if state.get("dropped"):
        lines += [
            "",
            "Відкинуто зауважень з неіснуючими номерами рядків: "
            + str(len(state["dropped"]))
            + ".",
        ]
    return "\n".join(lines)


SARIF_LEVEL = {"critical": "error", "major": "warning", "minor": "note"}


def to_sarif(
    state: dict, artifact: str = "input.py", tool_version: str = "1.0.0"
) -> dict:
    """SARIF 2.1.0 для зведених зауважень (для ЛР 4 і інтеграції з IDE / GitHub code scanning)."""
    findings = merged_findings(state)
    rules = sorted({f["rule"] for f in findings})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "code-review-team",
                        "version": tool_version,
                        "rules": [
                            {"id": r, "shortDescription": {"text": r}} for r in rules
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": f["rule"],
                        "level": SARIF_LEVEL.get(f["severity"], "note"),
                        "message": {
                            "text": f"{f['message']} Виправлення: {f['suggestion']}"
                        },
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": artifact},
                                    "region": {"startLine": f["line"]},
                                }
                            }
                        ],
                        "properties": {
                            "source": f.get("source", ""),
                            "priority": f.get("priority", 2),
                        },
                    }
                    for f in findings
                ],
            }
        ],
    }


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    return Event(message=f"Запит відхилено: {node_input}", output=None)
