@echo off
REM Dubbelklik: vergelijkt de twee nieuwste PDF's in de map "prijslijsten"
cd /d "%~dp0"
if not exist .venv (
  echo Eerste keer: programma installeren...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
.venv\Scripts\python -m prijscheck %*
pause
