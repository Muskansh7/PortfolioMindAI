# PortfolioMind AI

**Autonomous Portfolio Management System — VIT × Yubi Engineering Campus Challenge, Problem 5**

PortfolioMind AI is a deterministic, multi-agent-assisted portfolio management system that simulates continuous asset management across 50 synthetic client accounts over a 24-month horizon. It combines constrained portfolio optimization, independent compliance enforcement, risk analysis, simulated trade execution, and auditable portfolio monitoring.

**All financial activity is simulated. The application does not execute real brokerage transactions.**

## Key Features

- **Portfolio Optimization:** Mean-variance optimization using NumPy and SciPy, with mandate constraints and turnover penalties.
- **Market Intelligence:** Specialist workflow stages for market analysis and portfolio recommendations.
- **Risk Management:** Portfolio exposure, concentration, liquidity, and mandate risk checks.
- **Independent Compliance:** Deterministic policy validation before simulated trade execution.
- **Simulated Execution:** Transactional updates to cash and holdings with duplicate-execution protection.
- **Multi-Agent Coordination:** LangGraph coordinates specialist agents with deterministic fallback handling.
- **Auditability:** Execution records, compliance decisions, transaction history, and simulation reports.
- **Performance Monitoring:** Client-level portfolio performance and monthly simulation results.

## Architecture

```text
                  React + Vite Frontend
                           |
                           v
                    FastAPI Backend
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
       Market Analysis  Optimization  Risk Management
             |             |             |
             +-------------+-------------+
                           |
                           v
                 Independent Compliance
                           |
                    Approval Required
                           |
                           v
                 Simulated Execution
                           |
              +------------+------------+
              |                         |
              v                         v
        Portfolio Ledger            Audit Trail
              |
              v
       Simulation & Reporting
```

The compliance engine remains the final authority. Agent recommendations cannot bypass compliance approval.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 18, Vite 6, TypeScript |
| UI and Charts | Lucide React, Recharts |
| API | FastAPI, Pydantic 2 |
| Database | SQLAlchemy 2, SQLite |
| Database migrations | Alembic |
| Numerical computing | NumPy, SciPy |
| Agent orchestration | LangGraph |
| Testing | Pytest, Hypothesis |
| Deployment configuration | Docker Compose |

SQLite supports local evaluation. The application also supports PostgreSQL-compatible database configuration through `DATABASE_URL`.

## Project Structure

```text
PortfolioMindAI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── alembic/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
├── docs/
│   └── deployment.md
├── compose.yaml
├── Dockerfile.frontend
├── evaluate.ps1
├── evaluation-report.json
├── SUBMISSION.md
└── README.md
```

## Prerequisites

The development environment used for verification:

- Python 3.14.2
- Node.js 20.19.6
- npm 10.8.2

Docker Desktop is required only for Docker-based execution.

## Backend Setup

From the repository root:

```powershell
cd backend

..\venv\Scripts\python.exe -m pip install -r requirements.txt

copy .env.example .env

..\venv\Scripts\python.exe -m alembic upgrade head

..\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The API is available at:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI specification: http://127.0.0.1:8000/openapi.json

Keep the backend terminal running.

## Frontend Setup

Open a separate terminal from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open:

http://localhost:5173

The frontend communicates with the FastAPI backend. Start the backend before using API-dependent dashboard features.

**Frontend verification note:** The TypeScript project check passed. Frontend runtime and production build could not be verified in the development environment because Windows Application Control blocked Rollup's native Windows module. The frontend instructions are provided for reviewer verification in a permitted environment.

## Running the Simulation

With the backend running, execute the following PowerShell command from the repository root:

```powershell
.\evaluate.ps1
```

Alternatively, create a simulation through the API:

```powershell
$body = @{
    name = "Evaluation Run"
    seed = 20260501
    months = 24
    fee_bps = "10"
    slippage_bps = "5"
    crash_month = 12
    volatility_month = 9
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8000/api/v1/simulations" `
    -ContentType "application/json" `
    -Body $body
```

The evaluation uses synthetic market data and configurable crash and volatility scenarios. These results are simulation outputs, not historical investment performance.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/clients/{client_id}/compliance/validate` | Validate client compliance |
| POST | `/api/v1/clients/{client_id}/risk/analyze` | Analyze portfolio risk |
| POST | `/api/v1/clients/{client_id}/orders/execute` | Execute an approved simulated order |
| GET | `/api/v1/clients/{client_id}/orders` | Retrieve client orders |
| GET | `/api/v1/executions` | Retrieve execution records |
| POST | `/api/v1/clients/{client_id}/workflow` | Run the agent workflow |
| POST | `/api/v1/simulations` | Start a simulation |
| GET | `/api/v1/simulations/{run_id}` | Retrieve simulation results |
| GET | `/api/v1/simulations/{run_id}/months` | Retrieve monthly results |
| GET | `/api/v1/clients/{client_id}/performance` | Retrieve client performance |

See Swagger UI for request schemas and complete API documentation.

## Automated Tests

Run the backend test suite:

```powershell
cd backend
..\venv\Scripts\python.exe -m pytest -q
```

**Latest verified result: 39 tests passed, 0 failed.**

The tests cover backend functionality, compliance, execution, portfolio invariants, simulation behavior, and agent workflow handling.

## Latest Verified Evaluation

The latest fresh evaluation used 50 synthetic clients over 24 simulation months.

| Metric | Result |
|---|---:|
| Distinct clients | 50 |
| Simulation months | 24 |
| Completed client-months | 1,200 |
| Executed trades | 50 |
| Rejected trades | 1,795 |
| Executed compliance violations | 0 |
| Unsuitable executed trades | 0 |
| Duplicate executions | 0 |
| Negative cash incidents | 0 |
| Negative holdings | 0 |
| Reconciliation failures | 0 |
| Transactions | 50 |
| Audit records | 3,840 |
| Portfolio reconciliation | Passed |

**Measured runtime:**

| Measurement | Result |
|---|---:|
| Total wall-clock runtime | 25.182714 seconds |
| Simulation runtime | 22.686309 seconds |

Runtime measurements depend on the execution environment.

Machine-readable results are available in `evaluation-report.json`.

## Reviewer Verification

Reviewers can independently inspect and evaluate the project:

1. Clone the GitHub repository.
2. Install backend dependencies from `backend/requirements.txt`.
3. Configure the environment using `backend/.env.example`.
4. Apply database migrations using Alembic.
5. Start the FastAPI backend.
6. Run the automated backend test suite.
7. Execute `.\evaluate.ps1` from the repository root.
8. Inspect `evaluation-report.json` for simulation results and invariant checks.
9. Start the frontend using `npm ci` and `npm run dev` in a supported environment.

The backend evaluation script requires the API to be running first. It is not an independent one-command installation and startup routine.

## Docker

Docker Compose configuration is included.

```powershell
docker compose up --build
```

Expected service addresses:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Swagger: http://localhost:8000/docs

**Docker verification status:** Docker Compose configuration is included, but actual image execution was not verified because the Docker Desktop Linux engine daemon was unavailable in the development environment.

See [`docs/deployment.md`](docs/deployment.md) for Docker Compose, Render backend, and Vercel frontend deployment instructions.

## Known Limitations

- Market data and stress scenarios are synthetic rather than connected to a live market-data provider.
- The system performs simulated execution only; no brokerage integration is included.
- Sector is used as a proxy for issuer concentration where issuer-level metadata is unavailable.
- SQLite is intended for local evaluation; larger concurrent deployments should use PostgreSQL and appropriate connection pooling.
- Frontend runtime and Docker image execution remain unverified in the development environment.

## Submission Information

**Candidate:** Muskan Sharma

**Institution:** Vellore Institute of Technology, Bhopal

**Problem:** Problem 5 — Autonomous Portfolio Management System

**Repository:** https://github.com/Muskansh7/PortfolioMindAI

See [`SUBMISSION.md`](SUBMISSION.md) for the eight-section technical submission report and AI assistance audit log.

---

**PortfolioMind AI — A deterministic, auditable approach to autonomous portfolio management.**
