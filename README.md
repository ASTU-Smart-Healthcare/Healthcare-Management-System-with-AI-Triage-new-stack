# Healthcare Management System with AI Triage

Academic capstone project (synthetic data only). Modular monolith built with **Next.js (App Router)**, **FastAPI**, and **PostgreSQL (Supabase)**.

## Quick Start (Local Development)

### 1. Start PostgreSQL
```bash
docker compose -f infra/docker-compose.yml up -d
```

### 2. Backend Setup (`backend/`)
```bash
cd backend
cp .env.example .env
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs | Healthcheck: http://localhost:8000/health

### 3. Frontend Setup (`frontend/`)
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Web app: http://localhost:3000

### 4. Generate Typed API Client
With the backend running on port `8000`:
```bash
cd frontend
npm run gen:api
```
