# Робоче місце розробника (ЛР 4). Збирання: docker build -t code-review-workbench .
# Запуск: docker run -p 127.0.0.1:8501:8501 --env-file .env \
#   -v /шлях/до/kb-vault:/data/kb-vault -v /шлях/до/chroma_data:/data/chroma code-review-workbench
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OBSIDIAN_VAULT=/data/kb-vault CHROMA_PATH=/data/chroma WORKBENCH_DB=/data/state/workbench.db
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

RUN useradd --create-home --uid 10001 app && mkdir -p /data/state && chown -R app:app /data
WORKDIR /home/app/workbench
COPY --chown=app:app pyproject.toml uv.lock ./
USER app
RUN uv sync --frozen --no-dev
COPY --chown=app:app app ./app
COPY --chown=app:app kb ./kb
COPY --chown=app:app workbench ./workbench
COPY --chown=app:app streamlit_app.py ./
COPY --chown=app:app .streamlit ./.streamlit

VOLUME ["/data/kb-vault", "/data/chroma", "/data/state"]
EXPOSE 8501
# у контейнері слухаємо всі інтерфейси; назовні порт публікується лише на 127.0.0.1
CMD ["uv", "run", "--no-sync", "streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
