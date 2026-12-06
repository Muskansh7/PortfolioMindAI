# PortfolioMind AI Submission

**Problem number and title:** Problem 5 – Autonomous Portfolio Management System  
**Candidate name:** Muskan Sharma  
**Roll number:** 23BAI11155  
**Institution:** Vellore Institute of Technology, Bhopal  
**GitHub repository:** https://github.com/Muskansh7/PortfolioMindAI  
**Final submission commit SHA:** Supplied separately with the submission.

## 1. Problem Definition

PortfolioMind AI addresses the safe management of 50 synthetic client portfolios across a 24-month simulation horizon. The system optimizes portfolio allocations while enforcing client mandates, preventing unsuitable trades, maintaining cash and holdings consistency, and generating auditable simulation results. All financial activity is simulated; no real brokerage transactions are performed.

## 2. Solution Approach and User Use Case

The system combines FastAPI APIs, SQLAlchemy persistence, Pydantic validation, NumPy/SciPy optimization, deterministic compliance checks, risk analysis, simulated execution, and LangGraph-based agent coordination.

A user can create synthetic client portfolios, run a multi-month simulation, inspect monthly performance, review compliance decisions, and trace orders and execution records. Synthetic market scenarios are explicitly distinguished from historical market performance.

## 3. User Interface Design

The frontend uses React, Vite, and TypeScript. It provides dashboard, client, asset, order, audit, and simulation views backed by the API client. Dashboard metrics are derived from backend data, with loading, error, and empty states.

The TypeScript project check passed. Frontend runtime and production-build verification remain incomplete because Windows Application Control blocked Rollup's native Windows module in the development environment.

## 4. System Architecture and Mathematical Formulation

The system coordinates five workflow stages: Market Intelligence, Portfolio Optimization, Risk Management, Compliance, and Execution.

The optimization objective is:

`(λ/2) wᵀΣw − μᵀw + turnover_penalty × Σ|w − w₀|`

Subject to allocation, mandate equity, cash/liquidity, permitted asset-class, restricted-symbol, single-asset, sector-concentration, and turnover constraints.

HiGHS performs feasibility preflight, while SLSQP performs mean-variance optimization. Covariance matrices receive positive-eigenvalue regularization. Turnover is calculated from absolute target/current weight differences.

The deterministic compliance engine is the final authority. Agent recommendations cannot bypass compliance approval.

## 5. Invariants, Concurrency and Edge Conditions

Trade execution checks mandate versions, positive prices, sufficient cash or holdings, duplicate protection, and final compliance approval. Cash and holdings are updated transactionally, with corresponding transaction and audit records.

The system checks post-trade constraints and prevents negative cash balances, negative holdings, duplicate executions, and execution of non-compliant recommendations. Invalid optimization results and stale recommendations are rejected. Agent workflow failures use deterministic fallback handling without overriding compliance decisions.

## 6. Empirical Benchmarks and Performance Metrics

**Verified environment:** Windows, Python 3.14.2, FastAPI 0.124.4, SQLAlchemy 2.0.45, NumPy 2.5.5, SciPy 1.18.1, and LangGraph 1.2.25.

**Automated tests:** 39 passed, 0 failed.

**Latest fresh simulation:** 50 synthetic clients over 24 months.

| Metric | Result |
|---|---:|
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

**Runtime:** 25.182714 seconds wall-clock; 22.686309 seconds simulation runtime.

Detailed machine-readable results are provided in `evaluation-report.json`.

## 7. Trade-Off Analysis and Scalability Limits

SQLite and synchronous database operations are suitable for local assessment workloads. At approximately 10× scale, PostgreSQL, connection pooling, appropriate locking, and background worker queues would improve concurrency and throughput.

Monthly portfolio re-optimization adds computational cost, which could be reduced through market-snapshot caching and batched calculations. Sector concentration currently acts as a proxy for issuer concentration where issuer-level metadata is unavailable. The current system uses synthetic data and simulated execution rather than live market feeds or brokerage integration.

## 8. AI Assistance Audit Log

AI assistance was used for debugging, implementation guidance, test analysis, and documentation. Tools included ChatGPT and Cursor.

One identified defect involved simulation-month and performance endpoints returning raw SQLAlchemy `SimulationMonth` objects, resulting in Pydantic serialization errors and HTTP 500 responses. The correction introduced explicit ORM-aware Pydantic response schemas, including `SimulationMonthResponse`, `SimulationMonthPage`, and `ClientPerformanceResponse`, with regression tests.

A second optimization issue involved auxiliary turnover variables causing singular Jacobians and solver failures. The implementation was corrected to use direct weight differences in the objective and nonlinear turnover constraint.

A third workflow issue involved LangGraph occasionally returning an unadvanced pending compliance state. Completion validation and deterministic fallback handling were added to prevent incomplete workflows from proceeding as approved executions.
