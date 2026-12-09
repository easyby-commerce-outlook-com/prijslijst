@echo off
REM Dubbelklik: trendanalyse over alle PDF's in "prijslijsten"
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
set /p ZOEK="Zoek op artikelnummer of naam (leeg = alles): "
if "%ZOEK%"=="" (.venv\Scripts\python -m prijscheck trend) else (.venv\Scripts\python -m prijscheck trend --zoek "%ZOEK%")
pause
