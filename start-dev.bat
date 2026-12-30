@echo off
echo Starting AI-Based Fake Identity ^& Document Screening System...
start "Screening Backend (FastAPI)" cmd /k "cd /d %~dp0backend && .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
start "Screening Frontend (Vite)" cmd /k "cd /d %~dp0frontend && npm run dev"
echo.
echo Open in browser: http://localhost:5173
echo API Docs:        http://127.0.0.1:8000/docs
