@echo off
REM Dubbelklik om Prijscheck te starten (versie met Python; de .exe heeft dit niet nodig)
cd /d "%~dp0"
if not exist .venv (
  echo Eerste keer: programma wordt klaargezet, even geduld...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe -m prijscheck
