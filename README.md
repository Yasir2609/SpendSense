# SpendSense — Expense Claim Analyser

SpendSense is a web app for reviewing expense claims. It loads CSV data, summarizes spending, flags policy violations and duplicate claims, and saves finance review decisions in SQLite.

This project was built by Team 1 for the Microland Campus Build Challenge at VNIT Nagpur. The project brief describes five screens. **The current build includes four screens; Ask SpendSense was removed from the app and its API.**

## Team and module ownership

| Member | Name | GitHub username | Module owned |
| --- | --- | --- | --- |
| 1 | Mohammed Yasir Yusuf | [@Yasir2609](https://github.com/Yasir2609) | Upload and Overview, data loading, AI auto-categorization |
| 2 | Anjan Reddy Alluri | Not listed in the repository | Spend Dashboard |
| 3 | Devashish Ghodki | [@Devashish-Ghodki](https://github.com/Devashish-Ghodki) | Claims Explorer |
| 4 | Aditya Narsupalli | [@Aditya-Narsupalli](https://github.com/Aditya-Narsupalli) | Policy Review, business rules, duplicates, approve/reject workflow |
| 5 | Not listed in the repository | Not listed in the repository | Ask SpendSense is outside the current build |

## Screens

1. **Upload and Overview** — upload claims and policy CSVs; review totals, missing categories, duplicates, and a claims preview.
2. **Spend Dashboard** — explore spend by category, department, and month, with department and month filters and top employee summaries.
3. **Claims Explorer** — search, sort, and filter claims; inspect details and flags. Saved review statuses refresh automatically while the page is open.
4. **Policy Review** — inspect flagged claims, approve or reject with comments, and view pending, approved, and rejected totals.

The brief's **Ask SpendSense** natural-language question screen is not included in this build. The available LLM feature is AI-assisted categorization for claims with missing categories.

## Policy rules

- Meals: maximum ₹1,500 per claim.
- Local travel: maximum ₹3,000 per claim.
- Hotel: maximum ₹6,000 per night.
- Claims above ₹25,000 require Finance review.
- A duplicate has the same employee ID, claim date, merchant, and amount as another claim.
- A claim can have multiple flags, each with its own reason.

Review decisions persist in SQLite and are shared between Policy Review and Claims Explorer.

## Sample data

The `P1_SpendSense_Data` folder contains `expense_claims.csv` and `expense_policy.csv`. The claims file has 156 claims from September through November 2026, covering 20 employees and 5 departments. It includes 8 missing categories, 4 duplicate matches, and 2 claims over ₹25,000.

## Tech stack

- **Frontend:** Streamlit and Plotly
- **Backend:** FastAPI, Pydantic, Pandas, SQLAlchemy, and Uvicorn
- **Storage:** SQLite (`spendsense.db`)
- **AI:** configured LLM provider for category suggestions

## Run locally

Use Python 3.10 or newer.

1. Install the project dependencies from the repository root:

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and set the LLM provider and API key if you want to use AI categorization. Keep `.env` private; it is ignored by Git.

3. Start the backend from the repository root:

   ```bash
   python -m uvicorn app.main:app --app-dir backend --reload --port 8000
   ```

4. In a second terminal, start the frontend:

   ```bash
   cd frontend
   streamlit run app.py --server.port 8501
   ```

5. Open [http://localhost:8501](http://localhost:8501) and upload `P1_SpendSense_Data/expense_claims.csv` and `P1_SpendSense_Data/expense_policy.csv` on Upload and Overview.

The backend health endpoint is [http://localhost:8000/health](http://localhost:8000/health). The API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs).

## Main API routes

- `POST /api/v1/upload` and `GET /api/v1/upload/overview`
- `GET /api/v1/claims` and `POST /api/v1/claims/{claim_id}/category`
- `POST /api/v1/ai/categorise`
- `GET /api/v1/dashboard/summary`, `/category`, `/department`, and `/monthly`
- `GET /api/v1/policy/rules`, `/summary`, and `/flags`
- `POST /api/v1/claims/{claim_id}/approve`, `/reject`, and `/reset`
- `POST /api/v1/policy/reset-all`
