@echo off
rem 10 справжніх запусків робочого місця з Gemini (потрібен GEMINI_API_KEY у .env)
cd /d "%~dp0\.."
uv run python scripts\run_real.py
