# SpendSense — Expense Claim Analyser

Microland Campus Build Challenge · Team 1 (VNIT Nagpur)

## Overview
SpendSense replaces manual Excel expense checks with a browser-based FastAPI + Streamlit app that visualises company spend, searches and filters claims, flags policy violations and duplicates, and persists reviewer Approve/Reject decisions in SQLite.

## Team & Module Ownership

| Member | Name | GitHub Username | Module Owned | Status on `main` |
| :--- | :--- | :--- | :--- | :--- |
| Member 1 | Mohammed Yasir Yusuf | `Yasir2609` | Upload & Overview + Data Loader + AI Auto-categorise | On `upload-overview` branch (pending merge) |
| Member 2 | Anjan Reddy Alluri | — | Spend Dashboard + Shared `app.py` & `ui_helpers.py` | Done & merged |
| Member 3 | Devashish Ghodki | `Devashish-Ghodki` | Claims Explorer | Done & merged |
| Member 4 | Aditya Narsupalli | `Aditya-Narsupalli` | Policy Review (rules, duplicates, approve/reject/reset, SQLite persistence) | Done & merged |
| Member 5 | — | — | Ask SpendSense (AI chat) | Pending merge |

## Tech Stack
- **Backend:** Python 3.12, FastAPI (`/api/v1`), Pydantic, Pandas, SQLAlchemy, Uvicorn
- **Frontend:** Streamlit, Plotly, Requests (`frontend/utils/api_client.py`)
- **Database:** SQLite (`spendsense.db`)
- **LLM Config:** `.env` (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` — see `.env.example`)

## Setup & Run Locally

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   pip install -r frontend/requirements.txt
   ```
2. **Configure environment:**
   Copy `.env.example` to `.env` and fill in your `LLM_API_KEY` and `LLM_MODEL`.
3. **Start the FastAPI backend (port 8000):**
   ```bash
   uvicorn app.main:app --app-dir backend --reload --port 8000
   ```
4. **Start the Streamlit frontend (port 8501):**
   ```bash
   cd frontend
   streamlit run app.py --server.port 8501
   ```
5. **Run tests:**
   ```bash
   pytest tests -v
   ```

## Deployment Configs
- **Backend (Vercel):** `pyproject.toml` (`entrypoint = "backend.app.main:app"`) + `requirements.txt`
- **Frontend (Render):** `render.yaml` (`streamlit run frontend/app.py`, set `API_BASE_URL` to your deployed backend URL)
