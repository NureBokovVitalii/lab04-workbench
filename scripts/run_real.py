"""10 справжніх запусків робочого місця з Gemini однією командою і експорт журналу в CSV.

5 рев'ю (фрагменти eval/samples/*.py) + 5 питань до бази знань через сервісний шар.
Без GEMINI_API_KEY нічого не виконує і завершується з кодом 2.
Запуск: uv run python scripts/run_real.py   (результат: results/runs.csv, results/answers/*.md)
"""

import csv
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

QUESTIONS = [
    "Які зауваження треба виправити до злиття?",
    "Яка максимальна довжина рядка за PEP 8?",
    "Як захиститися від SQL-ін'єкції в sqlite3?",
    "Чому не можна писати порожній except?",
    "Чи можна розпаковувати pickle з недовірених даних?",
]


def main() -> int:
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        print("GEMINI_API_KEY не задано (.env). Запуски не виконано, даних не записано.")
        return 2
    from workbench.service import build_service

    svc = build_service()
    out = ROOT / "results"
    (out / "answers").mkdir(parents=True, exist_ok=True)
    for sample in sorted((ROOT / "eval" / "samples").glob("*.py")):
        run = svc.review_code(sample.read_text(encoding="utf-8"), sample.name)
        (out / "answers" / f"review_{sample.stem}.md").write_text(run.report, encoding="utf-8")
        (out / "answers" / f"review_{sample.stem}.sarif.json").write_text(run.sarif, encoding="utf-8")
        print(f"review {sample.name}: {run.findings} findings, {run.result.seconds} s")
        time.sleep(3)
    for i, q in enumerate(QUESTIONS, 1):
        ans = svc.ask(q)
        (out / "answers" / f"ask_{i}.md").write_text(ans.text, encoding="utf-8")
        print(f"ask {i}: {len(ans.sources)} sources, invalid {ans.invalid_citations}")
        time.sleep(3)
    rows = svc.history.list(limit=1000)
    with open(out / "runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"saved results/runs.csv ({len(rows)} rows); оцінки (rating) поставте в інтерфейсі")
    return 0


if __name__ == "__main__":
    sys.exit(main())
