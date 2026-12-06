# PortfolioMind AI

PortfolioMind AI is a deterministic, simulated portfolio-management backend. It does not execute real financial transactions.

## Architecture

- FastAPI and Pydantic 2 provide versioned API contracts.
- SQLAlchemy 2 and SQLite support local development; `DATABASE_URL` supports PostgreSQL-compatible deployments.
- NumPy and SciPy provide market statistics and constrained mean-variance optimization.
- Compliance is deterministic and independent of the agent workflow.
- Simulated execution updates holdings and cash atomically only after compliance approval.
- LangGraph 1.x coordinates specialist agents with a deterministic fallback.
- Alembic manages migrations.

## Setup

Tested environment:

- Python 3.14.2
- Node.js v20.19.6
- npm 10.8.2

```powershell
cd backend
..\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
..\venv\Scripts\python.exe -m alembic upgrade head
..\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API documentation:

- Swagger: `http://127.0.0.1:8000/docs`
- OpenAPI: `http://127.0.0.1:8000/openapi.json`

## Deterministic simulation

Run a 50-client, 24-month synthetic evaluation:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/simulations" `
  -ContentType "application/json" `
  -Body '{"name":"Evaluation Run","seed":20260501,"months":24,"fee_bps":"10","slippage_bps":"5","crash_month":12,"volatility_month":9}'
```

The market data, crash and volatility scenarios are synthetic fixtures. They are not historical performance claims.

## Key endpoints

- `POST /api/v1/clients/{client_id}/compliance/validate`
- `POST /api/v1/clients/{client_id}/risk/analyze`
- `POST /api/v1/clients/{client_id}/orders/execute`
- `GET /api/v1/clients/{client_id}/orders`
- `GET /api/v1/executions`
- `POST /api/v1/clients/{client_id}/workflow`
- `POST /api/v1/simulations`
- `GET /api/v1/simulations/{run_id}`
- `GET /api/v1/simulations/{run_id}/months`
- `GET /api/v1/clients/{client_id}/performance`

## Tests

```powershell
cd backend
..\venv\Scripts\python.exe -m pytest -q
```

## Docker evaluation

```powershell
docker compose up --build
```

Frontend: `http://localhost:5173`

Backend and Swagger: `http://localhost:8000/docs`

The backend migration runs automatically when the backend container starts.

Docker daemon verification: Docker Compose configuration is valid, but image execution could not be verified in this environment because the Docker Desktop Linux engine daemon was unavailable.



## Verified release metrics

- Backend pytest: 39 passed, 0 failed.
- Frontend TypeScript check: passed.
- Frontend production build: not verified on Windows because Application Control blocked the native Rollup module.
- Evaluation: 50 distinct clients, 24 months, 1,200 client-months completed.
- Executed trades: 50.
- Rejected trades: 1,795.
- Executed compliance violations: 0.
- Unsuitable executed trades: 0.
- Negative cash balances: 0.
- Negative holdings: 0.
- Duplicate executions: 0.
- Portfolio reconciliation: passed, with 0 reconciliation failures.
- Latest wall-clock evaluator runtime: 25.020924 seconds.
- Latest simulation runtime: 22.170902 seconds.
- Audit records: 3,840.
- Transactions: 50.
- Machine-readable report: `evaluation-report.json`.

Docker configuration is present, but actual Docker image execution has not been verified because the Docker Desktop Linux engine daemon was unavailable.

## Deployment

See [Deployment Guide](docs/deployment.md) for Docker Compose,
Render backend and Vercel frontend deployment instructions.

## One-command sample evaluation

With the backend running:

```powershell
.\evaluate.ps1
```
