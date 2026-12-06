# PortfolioMind AI

### Autonomous Portfolio Management System | VIT × Yubi Engineering Campus Challenge — Problem 5

PortfolioMind AI is a multi-agent-assisted portfolio management platform designed to simulate continuous asset management across 50 client accounts over a two-year investment horizon.

The system combines market intelligence, constrained portfolio optimization, risk management, independent compliance enforcement, simulated trade execution, and audit-based monitoring into a coordinated workflow.

Its primary objective is to maintain portfolio integrity, enforce client-specific investment mandates, prevent unsuitable trades, and provide reproducible and auditable simulation results.

> **Important:** PortfolioMind AI is an assessment and research project. All financial activity is simulated. It does not connect to a live brokerage or execute real financial transactions.

---

## 1. Key Features

- **Portfolio Optimization:** Mean-variance optimization using NumPy and SciPy, with allocation constraints and turnover penalties.
- **Market Intelligence:** Specialist workflow stage for market analysis and portfolio recommendations.
- **Risk Management:** Portfolio exposure, concentration, liquidity, and mandate-related risk checks.
- **Independent Compliance:** Deterministic policy validation before simulated trade execution.
- **Simulated Execution:** Transactional updates to cash and holdings with duplicate-execution protection.
- **Multi-Agent Coordination:** LangGraph-based coordination of specialist agents with deterministic fallback handling.
- **Auditability:** Execution records, compliance decisions, transaction history, and simulation reports.
- **Performance Monitoring:** Client-level portfolio performance and monthly simulation results.
- **Reproducible Evaluation:** Synthetic market scenarios, configurable simulation parameters, automated tests, and machine-readable evaluation reports.

## 2. System Architecture

PortfolioMind AI follows a modular architecture in which specialist workflow stages coordinate portfolio decisions while an independent compliance engine retains final approval authority.

```text
                    React + Vite Frontend
                             |
                             v
                      FastAPI Backend
                             |
                  Agent Orchestration Layer
                             |
             +---------------+---------------+
             |               |               |
             v               v               v
       Market Analysis  Optimization   Risk Management
             |               |               |
             +---------------+---------------+
                             |
                             v
                  Independent Compliance
                             |
                      Approval Required
                             |
                             v
                   Simulated Execution
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
           Portfolio Ledger          Audit Trail
                 |
                 v
          Simulation & Reporting
```

### Workflow

1. Market intelligence evaluates the available synthetic market information.
2. Portfolio optimization calculates target allocations within client mandates.
3. Risk management evaluates exposure and portfolio constraints.
4. Compliance independently validates proposed actions.
5. The execution layer processes approved simulated transactions.
6. Portfolio records, transaction history, and audit information are updated.

The compliance engine acts as the final authority. Agent recommendations cannot bypass compliance approval.

## 3. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 6, TypeScript |
| UI Components | Lucide React |
| Visualization | Recharts |
| Backend API | FastAPI |
| Validation | Pydantic 2 |
| ORM | SQLAlchemy 2 |
| Database | SQLite |
| Database Migrations | Alembic |
| Numerical Computing | NumPy, SciPy |
| Optimization | HiGHS, SLSQP |
| Agent Orchestration | LangGraph |
| Testing | Pytest, Hypothesis |
| Container Configuration | Docker, Docker Compose |

The backend supports PostgreSQL-compatible database configuration through `DATABASE_URL`. SQLite is used for local evaluation.

## 4. Repository Structure

```text
PortfolioMindAI/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   │
│   ├── tests/
│   ├── alembic/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
│
├── docs/
│   └── deployment.md
│
├── compose.yaml
├── Dockerfile.frontend
├── evaluate.ps1
├── evaluation-report.json
├── SUBMISSION.md
└── README.md
```

## 5. Prerequisites

The development environment used for the latest reported verification:

- Python 3.14.2
- Node.js 20.19.6
- npm 10.8.2
- Git

Docker Desktop is required for container-based execution.

## 6. Backend Installation and Setup

From the repository root, create and activate a Python virtual environment if one does not already exist:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install the pinned backend dependencies:

```powershell
cd backend
..\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure the environment:

```powershell
copy .env.example .env
```

Apply database migrations:

```powershell
..\venv\Scripts\python.exe -m alembic upgrade head
```

Start the backend:

```powershell
..\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Backend URLs

| Resource | URL |
|---|---|
| API Base URL | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| OpenAPI Specification | http://127.0.0.1:8000/openapi.json |

Keep the backend terminal running while using the frontend or evaluation script.

## 7. Frontend Installation and Setup

Open a separate terminal from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the application:

http://localhost:5173

The React frontend communicates with the FastAPI backend through the configured API client. Backend services must be running for API-dependent dashboard functionality.

**Frontend verification status:** The TypeScript project check passed. Runtime and production-build verification remain incomplete because Windows Application Control blocked Rollup's native Windows module in the development environment.

## 8. Running Portfolio Simulations

With the backend running, execute the evaluation script from the repository root:

```powershell
.\evaluate.ps1
```

The evaluation uses synthetic market data and configurable simulation scenarios.

### Example: Create a Simulation Through the API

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

Simulation parameters allow repeatable evaluation of portfolio behavior under different synthetic market conditions.

These outputs are simulated results and must not be interpreted as historical or guaranteed investment returns.

## 9. API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/clients/{client_id}/compliance/validate` | Validate client compliance |
| POST | `/api/v1/clients/{client_id}/risk/analyze` | Analyze portfolio risk |
| POST | `/api/v1/clients/{client_id}/orders/execute` | Execute an approved simulated order |
| GET | `/api/v1/clients/{client_id}/orders` | Retrieve client orders |
| GET | `/api/v1/executions` | Retrieve execution records |
| POST | `/api/v1/clients/{client_id}/workflow` | Run the agent workflow |
| POST | `/api/v1/simulations` | Create a simulation |
| GET | `/api/v1/simulations/{run_id}` | Retrieve simulation results |
| GET | `/api/v1/simulations/{run_id}/months` | Retrieve monthly results |
| GET | `/api/v1/clients/{client_id}/performance` | Retrieve client performance |

For complete request and response schemas, use the Swagger documentation at `/docs`.

## 10. Automated Testing

Run the backend test suite:

```powershell
cd backend
..\venv\Scripts\python.exe -m pytest -q
```

**Latest verified result: 39 passed, 0 failed.**

The test suite covers:

- Backend API functionality
- Portfolio and cash invariants
- Compliance validation
- Simulated trade execution
- Duplicate-execution protection
- Simulation behavior
- Agent workflow handling
- Edge-case and regression scenarios

## 11. Latest Verified Evaluation Results

The latest fresh evaluation covered 50 synthetic clients over a 24-month simulation horizon.

### Simulation Results

| Metric | Result |
|---|---:|
| Distinct clients | 50 |
| Simulation months | 24 |
| Expected client-months | 1,200 |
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

### Runtime Measurements

| Measurement | Result |
|---|---:|
| Total wall-clock runtime | 25.182714 seconds |
| Simulation runtime | 22.686309 seconds |

These measurements represent the latest recorded evaluation in the development environment. Runtime may vary across machines.

The complete machine-readable evaluation output is available in:

[`evaluation-report.json`](evaluation-report.json)

## 12. Reviewer Verification Guide

Reviewers can inspect the project using the following workflow:

1. Clone the GitHub repository.
2. Create a Python virtual environment.
3. Install pinned dependencies from `backend/requirements.txt`.
4. Configure the backend using `backend/.env.example`.
5. Apply database migrations.
6. Start the FastAPI backend.
7. Run the automated backend tests.
8. Execute `.\evaluate.ps1` from the repository root.
9. Inspect `evaluation-report.json`.
10. Start the React frontend using `npm ci` and `npm run dev`.

**Execution note:** The current evaluation script requires the backend API to be running first. A fully self-contained, one-command installation and startup routine is a remaining improvement.

## 13. Docker and Deployment

Docker configuration is included for container-based execution.

```powershell
docker compose up --build
```

Expected service addresses:

| Service | Address |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |

**Docker verification status:** Docker Compose configuration is present, but actual image execution has not been verified because the Docker Desktop Linux engine daemon was unavailable in the development environment.

For deployment configuration and hosting guidance, see [`docs/deployment.md`](docs/deployment.md).

## 14. Engineering Considerations and Current Limitations

The project prioritizes deterministic behavior, compliance enforcement, portfolio consistency, and reproducible evaluation.

Current limitations and areas for further engineering include:

- Synthetic market data is used instead of a live market-data provider.
- Brokerage integration and real financial execution are outside the project scope.
- Sector concentration is used as a proxy for issuer concentration where issuer-level metadata is unavailable.
- SQLite is intended for local assessment workloads; larger deployments would benefit from PostgreSQL and connection pooling.
- High-volume concurrent execution would require appropriate locking and background worker infrastructure.
- Frontend runtime, production build, and Docker image execution remain to be verified.
- The one-command end-to-end setup routine remains to be completed and tested.

## 15. Future Engineering Roadmap

Planned improvements include:

- A single-command setup and execution routine that initializes dependencies, applies migrations, starts services, and runs sample evaluation.
- Full Docker-based end-to-end verification.
- Frontend production-build and runtime verification.
- Improved PostgreSQL concurrency and persistence support.
- More extensive stress testing with larger client populations and adversarial market scenarios.
- Additional issuer-level concentration data and risk analytics.
- More comprehensive performance benchmarking under concurrent workloads.

## 16. Submission Information

**Candidate:** Muskan Sharma

**Roll Number:** 23BAI11155

**Institution:** Vellore Institute of Technology, Bhopal

**Challenge:** VIT × Yubi Engineering Campus Challenge

**Selected Problem:** Problem 5 — Autonomous Portfolio Management System

**GitHub Repository:** https://github.com/Muskansh7/PortfolioMindAI

For the detailed technical report, mathematical formulation, invariants, benchmarks, architectural trade-offs, and AI assistance audit log, see [`SUBMISSION.md`](SUBMISSION.md).

---

**PortfolioMind AI — Building auditable, constraint-aware autonomous portfolio management systems.**
