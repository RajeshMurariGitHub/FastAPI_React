# My First Project (FastAPI + React)

A full-stack starter project with a **FastAPI** backend (`backend/`) and a **React** frontend (`frontend/`).

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python 3.14 managed via `uv`)
- Node.js & npm

## Running the Project

### 1. Start the FastAPI Backend

```powershell
cd backend
uv run uvicorn main:app --reload --port 8000
```

- API health check: http://127.0.0.1:8000/api/health
- Interactive API docs (Swagger UI): http://127.0.0.1:8000/docs

### 2. Start the React Frontend

In a separate terminal:

```powershell
cd frontend
npm run dev
```

- App URL: http://localhost:5173
- Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.
"# FastAPI_React" 
