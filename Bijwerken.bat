@echo off
REM Haalt de nieuwste regels en code op uit de centrale repository
cd /d "%~dp0"
git pull --ff-only && .venv\Scripts\python tests\test_prijscheck.py
pause
