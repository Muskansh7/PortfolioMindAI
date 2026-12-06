# PortfolioMind AI Submission

**Problem number and title:** Problem 5 - Autonomous Portfolio Management System

**Candidate name:** Muskan Sharma

**Roll number:** 23BAI11155

**Institution:** Vellore Institute of Technology, Bhopal

**GitHub repository:** [https://github.com/Muskansh7/PortfolioMindAI](https://github.com/Muskansh7/PortfolioMindAI)

**Final submission commit SHA: supplied separately with the submission.**

## 1. Problem definition

PortfolioMind AI targets the safe management of 50 synthetic client portfolios over 24 simulation months. The system must optimize allocations, enforce each client's mandate, prevent unsuitable trades, preserve ledger reconciliation and provide auditable simulation results without real financial execution.

## 2. Solution approach and user use case

The backend provides FastAPI APIs, SQLAlchemy persistence, Pydantic contracts, deterministic NumPy/SciPy optimization, compliance, risk, simulated execution and LangGraph agent coordination. A sample user can seed 50 clients, create a simulation, inspect monthly results, review compliance decisions and trace agent or order activity. Synthetic output is labeled rather than presented as historical performance.

## 3. User interface design

The React/Vite interface preserves the existing visual design and now loads dashboard, client, asset, order, audit and simulation data through the existing API client. It includes loading, error and empty states. The dashboard shows backend-derived totals and clearly labels synthetic simulation values.

## 4. Architecture and mathematical formulation

The objective is:

`(lambda/2) wᵀΣw - μᵀw + turnover_penalty Σ|w-w0|`

subject to full allocation, mandate equity bounds, cash/liquidity bounds, permitted asset classes, restricted symbols, single-asset and sector caps and turnover limits. HiGHS performs feasibility preflight and SLSQP performs mean-variance optimization. Covariance matrices receive documented positive-eigenvalue regularization. Turnover is the sum of absolute target/current weight differences. The deterministic compliance engine is final authority; agent recommendations cannot bypass it.

## 5. Invariants, concurrency and edge conditions

Executed trades require the latest mandate version, valid positive prices, sufficient cash or holdings, duplicate protection and final compliance approval. Cash cannot become negative. Post-trade concentrations and liquidity constraints are validated. Holdings and cash are updated inside database transactions, with audit and transaction records. Stale recommendations, restricted assets and invalid optimization results are rejected. LangGraph and agent output failures fall back to safe deterministic status.

## 6. Empirical benchmarks and environment assumptions

Environment: Windows, Python 3.14.2, FastAPI 0.124.4, SQLAlchemy 2.0.45, NumPy 2.5.5, SciPy 1.18.1 and LangGraph 1.2.25.

Verified suite: 38 tests passed, zero failed and zero skipped.

Measured 50-client, 24-month fresh simulation: 50 executed trades, 1,795 rejected unsuitable/restricted attempts, zero executed compliance violations, zero unsuitable executed trades, zero duplicate executions, zero negative cash or holding incidents, reconciled 1,200 portfolio/cash records, 50 transactions and 3,840 audit records. The measured wall clock was 24.304518 seconds and the simulation runtime was 21.434209 seconds.

Thirty `/api/v1/health` requests: median 2.797 ms, p95 9.909 ms. Twenty repeated two-asset optimization calls: median 620.774 ms, p95 638.957 ms.

## 7. Trade-offs and scalability limits at 10x scale

SQLite and synchronous per-order database operations suit local assessment use but would require PostgreSQL, pooling, distributed locks and worker queues at 500 clients or larger horizons. Monthly re-optimization is computationally heavier without cached market snapshots or batching. Sector is used as issuer-concentration proxy until issuer metadata is populated consistently.

## 8. Mandatory AI assistance audit log

AI assistance found an actual Batch 4/5 defect: simulation-month and performance routes returned raw SQLAlchemy `SimulationMonth` objects, causing `PydanticSerializationError` and HTTP 500 responses. The technical diagnosis was missing `from_attributes=True` and explicit Pydantic response schemas. The fix added `SimulationMonthResponse`, `SimulationMonthPage`, `ClientPerformanceResponse`, ORM-aware `from_attributes=True`, and month/performance regression tests. A second real flaw was auxiliary turnover variables in SciPy optimization causing singular Jacobians and solver failures; the implementation was corrected to use direct weight differences in the objective and nonlinear turnover constraint.
 A third real flaw was LangGraph occasionally returning an unadvanced `pending` compliance state under the Python 3.14 environment. The workflow now validates that all five agents complete and reroutes to a deterministic fallback without allowing compliance override or unapproved submission.
