"""Робоче місце розробника: рев'ю коду Python командою агентів + база знань команди.

Запуск: uv run streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st

from workbench.service import WorkbenchService, build_service

MAX_TEAM_RUNS = 10            # захист квоти: запусків команди за сесію
MAX_QUESTIONS = 30            # питань до бази знань за сесію
NODE_LABELS = {
    "intake": "Перевірка коду", "retrieve_context": "Пошук правил команди в базі знань",
    "dispatch": "Новий раунд рецензування", "style_reviewer": "Рецензент стилю (PEP 8)",
    "bug_hunter": "Пошук помилок", "security_reviewer": "Рецензент безпеки",
    "reviews": "Збирання рецензій", "line_check": "Перевірка номерів рядків",
    "lead_reviewer": "Головний рецензент", "gate": "Рішення", "publish": "Формування звіту",
    "reject": "Код відхилено",
}

st.set_page_config(page_title="Робоче місце розробника", layout="wide")


@st.cache_resource
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService | None:
    if "service" in st.session_state:                 # тести і демонстраційний режим підставляють свій сервіс
        return st.session_state["service"]
    try:
        return cached_service()
    except Exception as exc:                          # немає сховища чи індексу
        st.error(f"Не вдалося запустити сервіс: {exc}")
        st.info("Перевірте .env (OBSIDIAN_VAULT, CHROMA_PATH, EMBED_MODEL) і виконайте індексацію: "
                "uv run python -m kb.indexer")
        return None


service = get_service()
if service is None:
    st.stop()

state = st.session_state
state.setdefault("messages", [])
state.setdefault("team_runs", 0)
state.setdefault("questions", 0)
if not service.model_ready:
    st.warning("GEMINI_API_KEY не задано: запуски моделі вимкнено. Додайте ключ у .env і перезапустіть застосунок.")

tab_ask, tab_team, tab_history = st.tabs(["Питання до бази знань", "Рев'ю коду", "Історія і метрики"])

# ---------------------------------------------------------------- UC1: база знань
with tab_ask:
    for message in state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    question = st.chat_input("Запитайте про правила кодування і рев'ю команди",
                             disabled=not service.model_ready or state.questions >= MAX_QUESTIONS)
    if question:
        state.questions += 1
        state.messages.append({"role": "user", "content": question})
        try:
            with st.status("Агент шукає в базі знань…", expanded=False) as status:
                def log(event: dict) -> None:
                    if event["author"] != "user" and event["text"]:
                        status.write(f"{event['author']}: {event['text'][:80]}")
                answer = service.ask(question, on_event=log)
                status.update(label="Відповідь готова", state="complete")
            sources = "\n".join(f"- [{s['label']}]({s['url']})" for s in answer.sources)
            content = answer.linked_text + (f"\n\n**Фрагменти, знайдені агентом:**\n{sources}" if sources else "")
            if answer.invalid_citations:
                content += "\n\n:warning: Посилання без підтвердження: " + ", ".join(answer.invalid_citations)
        except Exception as exc:
            content = f":warning: Помилка запуску асистента: {exc}"
        state.messages.append({"role": "assistant", "content": content})
        st.rerun()

# ---------------------------------------------------------------- UC2–UC4: рев'ю коду
with tab_team:
    with st.form("review_form"):
        upload = st.file_uploader("Файл .py для рев'ю", type=["py"])
        pasted = st.text_area("…або вставте код", height=180, placeholder="def find_user(name): ...")
        submitted = st.form_submit_button(
            "Запустити рев'ю", disabled=not service.model_ready or state.team_runs >= MAX_TEAM_RUNS)
    if submitted:
        code, filename = pasted, "input.py"
        try:
            if upload is not None:
                code, filename = service.decode_upload(upload.getvalue()), upload.name
            if not code.strip():
                st.warning("Завантажте файл .py або вставте код.")
            else:
                state.team_runs += 1
                with st.status("Команда рецензентів працює…", expanded=True) as status:
                    def show(event: dict) -> None:
                        base = event["node"].split("@")[0]
                        if base in NODE_LABELS:
                            route = f" → {event['route']}" if event["route"] else ""
                            status.write(f"{NODE_LABELS[base]}{route}")
                    state.last_run = service.review_code(code, filename, on_event=show)
                    status.update(label="Готово", state="complete", expanded=False)
        except Exception as exc:
            st.error(f"Рев'ю не виконано: {exc}")

    run = state.get("last_run")
    if run:
        if run.rejected:
            st.error(run.rejected)
        else:
            cols = st.columns(5)
            cols[0].metric("Зауважень", run.findings)
            cols[1].metric("Раундів", run.state.get("rounds", "—"))
            cols[2].metric("Викликів LLM", sum(run.result.llm_calls.values()))
            cols[3].metric("Токенів", run.result.tokens)
            cols[4].metric("Час, с", run.result.seconds)
            st.markdown(run.report)
            c1, c2 = st.columns(2)
            stem = run.filename.rsplit(".", 1)[0]
            c1.download_button("Завантажити звіт .md", run.report, file_name=f"{stem}_review.md")
            c2.download_button("Завантажити SARIF .json", run.sarif, file_name=f"{stem}.sarif.json",
                               mime="application/json")
            st.subheader("Перевірка людиною")
            reviewer = st.text_input("Ваше ім'я")
            confirmed = st.checkbox("Я перевірив зауваження і погоджуюся зберегти звіт")
            st.caption("Збережений звіт потрапить у папку Inbox/ вашого сховища Obsidian; після збереження переіндексуйте базу знань.")
            if st.button("Зберегти в Obsidian (Inbox)", disabled=not (confirmed and reviewer.strip())):
                path = service.save_review(run, reviewer)
                st.success(f"Збережено: {path.name}. Переіндексуйте базу знань.")
            rating = st.feedback("thumbs", key=f"rate_{run.run_id}")
            if rating is not None:
                service.rate(run.run_id, positive=bool(rating))

# ---------------------------------------------------------------- UC5: історія
with tab_history:
    summary = service.history.summary()
    cols = st.columns(4)
    cols[0].metric("Запусків", summary["runs"] or 0)
    cols[1].metric("Сер. викликів LLM", round(summary["avg_calls"] or 0, 1))
    cols[2].metric("Сер. час, с", round(summary["avg_seconds"] or 0, 1))
    share = summary["positive_share"]
    cols[3].metric("Позитивних оцінок", "—" if share is None else f"{share:.0%}")
    rows = service.history.list()
    if rows:
        frame = pd.DataFrame(rows)
        st.dataframe(frame, hide_index=True)
        st.download_button("Експорт CSV", frame.to_csv(index=False), file_name="runs.csv")
    else:
        st.caption("Запусків ще немає.")

with st.sidebar:
    st.header("Робоче місце розробника")
    st.caption("Етап ЖЦ ПЗ: 4 Конструювання")
    st.metric("Запусків рев'ю в сесії", f"{state.team_runs} / {MAX_TEAM_RUNS}")
    st.caption(f"Сховище Obsidian: {service.vault_name or 'не налаштовано'}")
