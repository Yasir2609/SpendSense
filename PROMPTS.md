# SpendSense — AI Prompts & Review Log (`PROMPTS.md`)

## Member 4 — Aditya Narsupalli (`Aditya-Narsupalli`) — Policy Review Module

### Key Prompts Used
1. **Shared Team Architecture & API Contract Prompt:**
   Enforced the common `/api/v1` FastAPI prefix, `{ "success": bool, "message": str, "data": ... }` response envelope, Pandas CSV processing, SQLAlchemy SQLite persistence, and strict FastAPI-over-HTTP separation for Streamlit (`frontend/utils/api_client.py`).
2. **Policy Rules & Strict Duplicate Engine Prompt:**
   Implemented dynamic policy limit loading from `P1_SpendSense_Data/expense_policy.csv` (`Meals > ₹1,500`, `Travel - Local > ₹3,000`, `Hotel > ₹6,000/night`, `Any > ₹25,000` Finance review), multi-flag accumulation per claim, and strict 4-field duplicate detection (`employee_id + claim_date + merchant + amount_inr`, excluding `claim_id`).
3. **Persistence & Business-Rule Blocking Prompt:**
   Built SQLAlchemy persistence in `policy_reviews` (`spendsense.db`) so `Pending` / `Approved` / `Rejected` statuses and comments survive browser refreshes and restarts, while blocking empty-comment rejections and un-commented `DUPLICATE` / `> ₹25,000` approvals with `400` errors.
4. **Policy Review UI & End-to-End Verification Prompt:**
   Built the two-column `Flagged queue` + `Decision` Streamlit UI (`4_Policy_Review.py`) with `Pending` / `Approved` / `Rejected` / `All` tabs, `Reset` / `Reset All` controls, and 9 end-to-end UI + backend test cases.

### AI Mistakes Caught & Fixed
1. **SQLite File Lock on Windows (`WinError 32`):**
   Using `with sqlite3.connect(...) as conn:` only commits/rolls back transactions and does not close the file handle on Windows. Replaced it with SQLAlchemy session management and explicit `close()` / `engine.dispose()` cleanup.
2. **Streamlit Dark-Mode Contrast & Rerun Bugs:**
   Caught low-contrast `st.caption` / `st.success` text on light cards, CSS specificity where `div.stButton > button[kind="secondary"]` overrode the `Review` button color, hidden sidebar expand controls when hiding `stToolbar`, and tab switches not syncing the right-hand Decision panel to the active tab's filtered list.
3. **Duplicate Rule Integrity:**
   Verified that `duplicate_key()` strictly enforces all four fields (`employee_id`, `claim_date`, `merchant`, `amount_inr`) and never weakens the check or compares `claim_id`.
