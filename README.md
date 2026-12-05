# AuraRupee — Full-Stack Gamified Financial Intelligence

AuraRupee unifies the React/Three.js frontend (`frontend/AuraRupee`), the FastAPI + SQLite backend (`backend/`), and the deterministic AI/Rule engines (`ai/`) into a single deployable application.

## Architecture

- **Frontend (`frontend/AuraRupee/`)**: React 19, Vite, Tailwind CSS, Three.js / React Three Fiber 3D Nexus Plaza, synced with the FastAPI backend via `src/api/client.ts`.
- **Backend (`backend/app/`)**: FastAPI + async SQLAlchemy + SQLite (`aurarupee.db`), serving:
  - `/api/v1/world/*` — full RPG & financial state persistence, server-side boss mission / side quest claims, vault unlocks, and `TokenLedger` audit trail
  - `/api/v1/ai/*` — deterministic Financial DNA, Decision Lab simulation, SpendSense insights/micro-lessons, and optional Gemini coach enrichment
  - `/api/v1/transactions`, `/api/v1/budgets`, `/api/v1/spendsense`, `/api/v1/flexifi`, `/api/v1/quests`, `/api/v1/spend-bosses`
  - Built frontend SPA at `/` when `frontend/AuraRupee/dist` (or `AURARUPEE_STATIC_DIR`) is present
- **AI Track (`ai/`)**: Pure deterministic rule engines (`financial_dna.py`, `decision_simulator.py`, `insights_engine.py`, `quest_engine.py`, `difficulty_scaling.py`).

## Run Locally (Unified Production Build)

Double-click or run:
```bat
start.bat
```
Or in PowerShell:
```powershell
.\start.ps1
```

Pass `--build` to `start.bat --build` to force a fresh frontend build, or a custom port like `start.bat 9000`.
Open `http://127.0.0.1:8000` (API docs at `http://127.0.0.1:8000/docs`).

## Run in Development (Hot Reload)

Terminal 1 (Backend):
```powershell
cd backend
.\.venv311\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Terminal 2 (Frontend with `/api` proxy to port 8000):
```powershell
cd frontend\AuraRupee
npm run dev
```

## Deploy

- **Docker / Docker Compose**: `docker compose up --build`
- **Render**: Connect repo with `render.yaml` (Docker runtime, health check `/api/v1/health`).
- **Separate Hosting**: Set `VITE_API_BASE_URL` when building the frontend to point to your deployed FastAPI URL.
