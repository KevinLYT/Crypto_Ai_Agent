@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating a local Python environment...
    python -m venv .venv || goto failed
)
if not exist ".venv\Scripts\uvicorn.exe" (
    echo Installing Tracewell dependencies...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
)
echo Open http://127.0.0.1:8000/ once the server is ready.
echo Keep this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto failed
exit /b 0

:failed
echo If port 8000 is in use, check http://127.0.0.1:8000/ for an existing server.
echo For setup instructions, see README.md.
pause
exit /b 1
