# lab04-workbench

ЛР 4 «Робоче місце розробника: інтерфейс до мультиагентної системи і бази знань», варіант 1:
етап «4 Конструювання», користувач – розробник; артефакти – звіт рев'ю .md і коментарі SARIF .json;
додаткова функція – завантаження файла .py для рев'ю.

| Шлях | Що це |
|---|---|
| `app/` | мультиагентна система рев'ю коду (ЛР 3) + вузол `retrieve_context`, асистент бази знань |
| `kb/` | база знань (ЛР 2): сховище, фрагменти, ембединги, Chroma, дії пошуку |
| `kb-extension/Конструювання/` | нотатки з правилами кодування, які додано до сховища kb-vault |
| `workbench/` | сервісний шар: runner (події агентів), storage (SQLite), exporters (.md, SARIF, нотатка), service |
| `streamlit_app.py` | інтерфейс: три вкладки |
| `tests/` | 20 тестів сервісу та інтерфейсу (AppTest), демонстраційний режим, e2e Playwright |
| `eval/` | SUS, шаблони юзабіліті-оцінювання, приклади коду |
| `scripts/run_real.*` | 10 справжніх запусків з Gemini і експорт журналу |
| `Dockerfile` | образ з користувачем без root, сховище та індекс – томами |
| `WORKBENCH-CARD.md` | паспорт робочого місця |

```bash
cp .env.example .env                  # ключ Gemini, шлях до kb-vault, індекс Chroma
uv run python -m kb.indexer           # індекс сховища (якщо не побудовано)
uv run pytest -q                      # тести без мережі
uv run streamlit run streamlit_app.py # http://localhost:8501
PYTHONPATH=. uv run streamlit run tests/demo_app.py   # демонстраційний режим без ключа
```
