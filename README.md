# AI-Driven Healthcare Management Platform with MCP-Based API Integration

> **Important Notice:** This platform uses **100% synthetic demonstration data** and **simulated payment records**. It does **not** process real patient data, process real payments, provide medical diagnoses, or replace professional medical advice.

---

## Project Overview

**CarePulse AI** is a full-stack healthcare management platform built with **FastAPI**, **MySQL 8**, **SQLAlchemy 2.x**, **Alembic**, **React + TypeScript + Tailwind CSS**, **Scikit-learn**, a **configurable LLM chatbot**, and an **official MCP Python SDK v2 (`MCPServer`)** integration.

It is designed as a modular, database-backed, security-conscious portfolio project demonstrating backend architecture, RBAC, race-safe scheduling, billing workflows, machine learning pipelines, AI orchestration, and MCP tool integration.

---

## Features

- **Authentication & RBAC:** Patient self-registration, Admin/Doctor/Patient login, Argon2 password hashing (`pwdlib`), HS256 JWT (`PyJWT`), OAuth2 Swagger Authorize support, protected React routes, and audit logging.
- **Patient Management:** CRUD, search, soft-delete/deactivate, appointment history, and strict ownership isolation.
- **Doctor Management:** CRUD, specialization search/filtering, weekly availability windows, soft-delete, and privacy-aware schedule views (patient identities redacted for patient callers).
- **Appointment Management:** Booking, updating/rescheduling, cancelling, filtering by doctor/date/status, status workflow (`scheduled`, `completed`, `cancelled`, `no_show`), and **dual-layer double-booking prevention** (service validation + DB unique `active_slot_key`).
- **Billing & Simulated Payments:** Invoice generation linked to appointments, tax/total calculation, status updates (`pending`, `paid`, `cancelled`), simulated payment ledger, and summary totals.
- **Live Dashboard Analytics:** 6 KPI cards and 4 Recharts visualizations (monthly appointments, status distribution, monthly revenue, no-show rate trends) powered by `/api/dashboard/overview` — zero hardcoded frontend stats.
- **Machine Learning (2 Independent Random Forest Workflows):**
  1. **Appointment No-Show Prediction** — Estimates no-show probability with preprocessing, feature engineering, confusion matrix, precision/recall/F1, ROC-AUC, and Joblib persistence.
  2. **Patient Risk Classification Demonstration** — Clinically unvalidated, synthetic educational tiers (`demo_low`, `demo_moderate`, `demo_elevated`) with confidence, feature importances, and clear non-clinical disclaimers.
- **AI Healthcare Assistant Chatbot:** Configurable LLM intent router (`mock`, `openai`, `gemini`, `ollama`), persistent conversation history (`chat_sessions`/`chat_messages`), inline two-step confirmation for write operations, and **zero raw SQL access**.
- **MCP Server Integration (`mcp 2.4.0`):** Standalone stdio `MCPServer` exposing 7 validated, JWT-authenticated, ownership-enforced healthcare tools wired directly into the chatbot via an MCP client bridge.

---

## Architecture

```mermaid
flowchart LR
    UI["React + TS + Vite + Tailwind (Recharts)"]
    API["FastAPI REST API (/api/*)"]
    Auth["JWT + Argon2 + RBAC"]
    Svc["Service Layer & Audit Logger"]
    ML["ML Inference Service (.joblib)"]
    Bot["AI Chat Orchestrator (LLM Adapter)"]
    MCPClient["MCP Client Bridge"]
    MCPServer["MCPServer (mcp Python SDK v2)"]
    DB[("MySQL 8.4 (SQLAlchemy + Alembic)")]
    LLM["Configurable LLM (Mock / OpenAI / Gemini / Ollama)"]

    UI -->|"Axios + Bearer JWT"| API
    API --> Auth --> Svc --> DB
    API --> ML --> DB
    API --> Bot --> LLM
    Bot --> MCPClient --> MCPServer --> Svc
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the database schema, RBAC matrix, and technical interview notes.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Axios, React Router, Recharts, Lucide Icons |
| **Backend** | Python, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, `pydantic-settings`, `pwdlib[argon2]`, `PyJWT` |
| **Database** | MySQL 8.4 (Docker Compose), `PyMySQL` + `cryptography` |
| **Machine Learning** | Scikit-learn, Pandas, NumPy, Joblib (Random Forest Classifier) |
| **AI & MCP** | Configurable LLM adapter (`httpx`), MCP Python SDK v2 (`MCPServer`) |
| **Testing & Tooling** | Pytest, FastAPI `TestClient`, Postman v2.1 collection, Git/GitHub |

---

## Installation & Setup

### Prerequisites

- **Python** 3.11+ (project venv tested on Python 3.14.5)
- **Node.js LTS** (required for the React/Vite frontend)
- **Docker Desktop** (recommended for MySQL 8.4 and Linux ML training)
- **Git**

### 1. Environment Configuration

Copy the template and update secrets before production/demo sharing:

```powershell
cd "d:\AI healthcare\backend"
Copy-Item .env.example .env
```

Key variables in `backend/.env`:
- `DATABASE_URL` — MySQL SQLAlchemy URL (`mysql+pymysql://...`)
- `JWT_SECRET_KEY` — Long random secret string (never commit!)
- `LLM_PROVIDER` — `mock` (default, no key required), `gemini`, `openai`, or `ollama`
- `LLM_API_KEY` / `LLM_MODEL` / `LLM_BASE_URL` — Optional provider settings

### 2. Backend Virtual Environment

```powershell
cd "d:\AI healthcare\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Database Setup (MySQL 8.4 via Docker Compose)

Make sure Docker Desktop is running:

```powershell
cd "d:\AI healthcare"
docker compose up -d mysql
docker compose ps
```

Generate/apply the Alembic schema and run the idempotent synthetic seed script:

```powershell
cd "d:\AI healthcare\backend"
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "initial schema"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.database.seed
```

Synthetic demo accounts created by `seed.py`:
- **Admin:** `admin@healthcare.demo` (password: `SEED_ADMIN_PASSWORD` from `backend/.env`)
- **Doctor:** `aanya.sharma@healthcare.demo` / `DoctorDemo!123`
- **Patient:** `arjun.verma@example.demo` / `PatientDemo!123`

### 4. Backend Startup

```powershell
cd "d:\AI healthcare\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

### 5. Frontend Startup

```powershell
cd "d:\AI healthcare\frontend"
npm install
npm run dev
```

- Dashboard URL: `http://localhost:5173` (Vite proxies `/api` to `http://127.0.0.1:8000`).
- Production build check: `npm run build`

---

## Machine Learning Training Instructions

Generate synthetic datasets and train both Random Forest models:

```powershell
cd "d:\AI healthcare\backend"
.\.venv\Scripts\python.exe -m ml.training.generate_datasets
.\.venv\Scripts\python.exe -m ml.training.train_no_show
.\.venv\Scripts\python.exe -m ml.training.train_patient_risk
```

Outputs created locally:
- Datasets: `backend/ml/datasets/*.csv`
- Models (git-ignored): `backend/ml/models/no_show_rf.joblib`, `backend/ml/models/patient_risk_rf.joblib`
- Metrics & confusion matrices: `backend/ml/evaluation/*.json`

> **Windows Application Control note:** If your Windows Smart App Control policy blocks compiled `scikit-learn` `.pyd` DLLs locally, run the training commands cleanly inside a Linux container:
> ```powershell
> docker run --rm -v "d:\AI healthcare\backend:/app" -w /app python:3.12-slim bash -c "pip install -q scikit-learn pandas numpy joblib && python -m ml.training.train_no_show && python -m ml.training.train_patient_risk"
> ```

---

## MCP Server Configuration

Run the standalone MCP server over `stdio`:

```powershell
cd "d:\AI healthcare\backend"
.\.venv\Scripts\python.exe -m mcp_server.server
```

Example MCP client JSON entry:

```json
{
  "mcpServers": {
    "healthcare-mcp-server": {
      "command": "d:/AI healthcare/backend/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server.server"],
      "cwd": "d:/AI healthcare/backend"
    }
  }
}
```

Exposed authorized tools:
1. `get_patient_profile`
2. `get_patient_appointments`
3. `get_available_doctors`
4. `book_appointment` *(requires `confirm=true`)*
5. `cancel_appointment` *(requires `confirm=true`)*
6. `get_invoice_details`
7. `get_no_show_prediction`

---

## API Endpoints Overview

Import [docs/postman_collection.json](docs/postman_collection.json) into Postman for all **42 endpoint operations across 9 folders**.

| Group | Key Endpoints |
| :--- | :--- |
| **Health** | `GET /api/health` |
| **Auth** | `POST /api/auth/register`, `/login`, `/token`, `/logout`, `GET /api/auth/me` |
| **Patients** | `POST/GET /api/patients`, `GET /api/patients/me`, `GET/PUT/DELETE /api/patients/{id}`, `GET /api/patients/{id}/appointments` |
| **Doctors** | `POST/GET /api/doctors`, `GET/PUT/DELETE /api/doctors/{id}`, `PUT /api/doctors/{id}/availability`, `GET /api/doctors/{id}/schedule` |
| **Appointments** | `POST/GET /api/appointments`, `GET/PUT/DELETE /api/appointments/{id}`, `PATCH /api/appointments/{id}/status`, `POST /api/appointments/{id}/cancel` |
| **Billing** | `POST/GET /api/invoices`, `GET /api/invoices/summary`, `GET /api/invoices/{id}`, `PATCH /api/invoices/{id}/status`, `POST/GET /api/payments` |
| **Dashboard** | `GET /api/dashboard/overview` |
| **ML** | `POST /api/ml/no-show/predict`, `POST /api/ml/patient-risk/predict`, `GET /api/ml/metrics`, `GET /api/ml/predictions` |
| **AI Assistant** | `POST /api/chat/message`, `GET /api/chat/sessions`, `GET /api/chat/sessions/{session_token}` |

---

## Running Tests

Tests run against an isolated seeded in-memory relational database (`StaticPool`), so they execute without touching MySQL:

```powershell
cd "d:\AI healthcare\backend"
.\.venv\Scripts\pytest.exe -v
```

Latest verified status on this machine: **`20 passed, 2 skipped`** (`test_ml.py` skips cleanly when `.joblib` artifacts are not yet generated locally; `test_ml_fallback.py` verifies safe `503` degradation).

---

## Screenshots

Add screenshots here after running the frontend dashboard with MySQL connected:

- *Overview Dashboard (6 KPI cards + 4 Recharts charts)* — `docs/screenshots/overview.png`
- *Appointments & Double-Booking Guard* — `docs/screenshots/appointments.png`
- *Billing & Simulated Payments* — `docs/screenshots/billing.png`
- *AI Predictions (No-Show & Demo Classifier)* — `docs/screenshots/predictions.png`
- *AI Healthcare Assistant with MCP Confirmation Card* — `docs/screenshots/assistant.png`

---

## Future Improvements

- Refresh token rotation & server-side JWT revocation list (Redis).
- Full Alembic container entrypoint + Docker Compose profiles for `backend`, `frontend`, and `mysql`.
- Real-time appointment reminders (email/SMS sandbox integration) and reschedule notifications.
- Expanded CI/CD workflow (GitHub Actions running `pytest`, `ruff`, and `npm run build`).
- Multi-clinic tenancy and paginated cursor queries for large datasets.
- Calibration plots, SHAP explanations, and drift monitoring for the synthetic ML models.
