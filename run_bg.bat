@echo off
rem Chain Book Forge - start server in background (no console window).
rem pythonw.exe has sys.stdout/stderr = None, so launch_bg.py redirects them to
rem logs\server.log first; otherwise run.py crashes silently.
cd /d "%~dp0"
set "PYW=.venv\Scripts\pythonw.exe"
if exist "%PYW%" (
  start "" "%PYW%" launch_bg.py --host 127.0.0.1 --port 7860
) else (
  start "" pythonw launch_bg.py --host 127.0.0.1 --port 7860
)
