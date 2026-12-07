<div align="center">

<img src="docs/media/readme-banner.webp" alt="MEDNEXUS" width="820" />

# Medicine. Before the crisis.

**Predictive medicine supply intelligence for a more resilient healthcare network.**

[![Live demo](https://img.shields.io/badge/LIVE_DEMO-Explore_MEDNEXUS-873c32?style=for-the-badge)](https://mednexus-zww3.onrender.com/) [![Python](https://img.shields.io/badge/Python-3.12-315b4c?style=for-the-badge&logo=python&logoColor=white)](https://python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-Intelligence-00897B?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![React](https://img.shields.io/badge/React-TypeScript-315b4c?style=for-the-badge&logo=react)](https://react.dev/)

**🏆 PromptWars × Technical Community University | AI-driven medicine supply intelligence**

![Research](https://img.shields.io/badge/DATA-SIMULATED-b87949?style=flat-square) ![Optimization](https://img.shields.io/badge/SOLVER-SciPy_MILP-315b4c?style=flat-square) ![Auth](https://img.shields.io/badge/Auth-Supabase-3ECF8E?style=flat-square&logo=supabase&logoColor=white) ![Deployment](https://img.shields.io/badge/Deployment-Render-38251d?style=flat-square&logo=render)

[Live workspace](https://mednexus-zww3.onrender.com/) · [Scientific results](#scientific-evidence) · [Architecture](#architecture) · [Run locally](#run-locally) · [API](#api-reference)

<img src="docs/media/readme-healthcare.webp" width="100%" alt="Illustrative Indian healthcare, medicine distribution and supply" />

*Illustrative imagery; not actual partner facilities.*

</div>

## 🩺 The problem

A medicine can be unavailable in one hospital while surplus stock sits elsewhere. Expiry, uncertain demand and supplier delays turn fragmented inventory into preventable supply failures. Conventional dashboards describe inventory; MEDNEXUS investigates what may happen next and what can feasibly be done about it.

**Our approach:** connect demand forecasting, batch-level inventory, constrained allocation and counterfactual simulation in one explainable decision-support workspace. The system recommends actions; humans decide whether to approve them.

> **Research scope:** all healthcare records and facilities are simulated. No physical intervention, clinical recommendation or real procurement is executed.

## 🌐 The network at a glance

<div align="center">

![Facilities](https://img.shields.io/badge/FACILITIES-25-315b4c?style=for-the-badge) ![Medicines](https://img.shields.io/badge/MEDICINES-100-873c32?style=for-the-badge) ![Records](https://img.shields.io/badge/RESEARCH_RECORDS-912500-b87949?style=for-the-badge)

</div>

| 25 facilities | 100 medicines | 258 directed routes | 10 suppliers |
|:---:|:---:|:---:|:---:|
| 3 warehouses, 8 hospitals, 7 CHCs, 7 PHCs | Vital, essential and necessary | Transport and cold-chain constraints | Lead-time and reliability profiles |
| **225,000** | **912,500** | **42** | **6** |
| Demo daily records | Research daily records | Causal forecasting features | Synthetic crisis scenarios |

## 🧭 Eight intelligence sectors, one connected workspace

| Sector | Intelligence | Decision supported |
|---|---|---|
| **🌐 01 · NEXUS** | Interactive geographic and 3D digital twin | Where are vulnerable facilities and supply corridors? |
| **🔮 02 · ORACLE** | Demand forecasts, uncertainty and stockout risk | What may run out, and when? |
| **⏳ 03 · CHRONOS** | Batch expiry and financial exposure | Which inventory may expire unused? |
| **🔀 04 · FLUX** | Integer redistribution and joint allocation | Where can stock move within shared constraints? |
| **📦 05 · ORIGIN** | Procurement quantities and supplier lead times | What needs replenishment? |
| **🌪️ 06 · PARADOX** | Counterfactual replay and adaptive crisis analysis | How might intervention change a stressed future? |
| **🛡️ 07 · SENTINEL** | Explainable risk investigation and Decision Passport | What evidence supports the recommendation? |
| **🔬 08 · AXIOM** | Model evaluation and scientific evidence | How reliable is the underlying methodology? |

### 🧠 CORTEX 2.0 — computational copilot

CORTEX translates supported natural-language patterns into live API investigations, retains selected conversation parameters and exports evidence reports. It supports budget comparisons, medicine IDs, forecast horizons, expiry investigations and demand stress. It is a structured intent-based assistant, not a generative LLM.

Try `Budget 25000 for MED-001 and MED-002`, followed by `What if we reduce the budget to 10000?`, or `Simulate 2x demand stress for 14 days`. Standard joint budget allocation and adaptive crisis allocation are separate computational workflows.

<a name="architecture"></a>

## 🏗️ Architecture

```mermaid
flowchart TD
 A[Seeded synthetic data engine] --> B[(SQLite batch and demand ledger)]
 B --> C[Temporal features and chronological evaluation]
 C --> D[Forecasts and uncertainty]
 D --> E[Monte Carlo stockout risk]
 D --> F[FEFO expiry and donor protection]
 F --> G[Single-medicine MILP]
 G --> H[Joint integer allocation]
 D --> I[Adaptive crisis allocation]
 I --> J[Conserved FEFO replay]
 E --> K[FastAPI]
 H --> K
 J --> K
 K --> L[React intelligence workspace and CORTEX]
 M[Supabase Auth] --> L
 L --> N[Human review]
 classDef data fill:#e9d6bd,stroke:#a96c42,color:#38251b;
 classDef science fill:#dce9df,stroke:#315b4c,color:#19382c;
 classDef action fill:#f3d9d1,stroke:#873c32,color:#57241e;
 class A,B,C data;
 class D,E,F,G,H,I,J science;
 class K,L,M,N action;
```

| Layer | Implementation |
|---|---|
| Experience | React, TypeScript, Vite, Three.js, Recharts |
| API and deployment | FastAPI, Uvicorn, Docker, Render |
| Data | SQLite, seeded synthetic generator |
| Forecasting | NumPy, scikit-learn, Croston SBA, seasonal naive, Random Forest, histogram gradient boosting |
| Optimization | SciPy MILP, shared integer allocation, scenario-specific greedy allocation |
| Authentication | Supabase email/password, session management and recovery |
| Reliability | Bounded TTL cache, pytest, GitHub Actions configuration |

## ⚙️ How the intelligence works

### 🔮 1. Forecast before stockout

Chronological training and evaluation avoid random mixing of future and past observations. Candidate demand models are selected using validation error. Forecast uncertainty feeds stockout simulation, which estimates shortage probability and projected inventory under model assumptions.

### 📦 2. Protect inventory before moving it

FEFO (first-expiry-first-out) projections track usable batches. Redistribution considers protected donor stock, batch expiry, recipient shortage, arrival timing, route capacity and cold-chain compatibility. Single-medicine MILP balances weighted shortage reduction against transport costs.

### ⚖️ 3. Allocate across competing needs

The joint integer allocation layer selects partial quantities from independently generated feasible proposals. Its objective maximizes criticality-weighted allocated units subject to shared storage, route capacity and procurement budget. This is not an unrestricted global network optimum or a measure of patient outcomes.

### 🌪️ 4. Stress-test decisions

Adaptive crisis analysis recomputes transfer and procurement quantities under increased demand, a procurement budget and optional facility logistics isolation. A deterministic batch-level replay compares identical demand with and without proposed interventions. Direct route isolation is supported; multi-hop cascade propagation is not.

```text
Opening inventory + external receipts
= fulfilled demand + expired inventory + closing inventory + in-transit inventory
```

<a name="scientific-evidence"></a>

## 🔬 Scientific evidence

The committed [benchmark report](docs/final-benchmark.json) contains the actual demo evaluation and crisis experiments. All results below are synthetic, not clinical outcomes.

<div align="center">

![Forecast](https://img.shields.io/badge/HELD_OUT_WAPE-20.9%25_relative_reduction-315b4c?style=for-the-badge)
![Crisis](https://img.shields.io/badge/2x_STRESS-95.3%25_simulated_unmet_reduction-873c32?style=for-the-badge)

</div>

### 📈 Forecasting — demo dataset

| Model | Validation WAPE | Held-out WAPE | Held-out MAE |
|---|---:|---:|---:|
| Seasonal naive | 86.00% | 87.07% | 2.1515 |
| **Croston SBA (selected)** | **68.95%** | **68.85%** | **1.7011** |
| Random Forest | 69.46% | 69.10% | 1.7074 |
| Histogram gradient boosting | 69.81% | 69.23% | 1.7107 |
| Quantile median | 88.55% | 87.84% | 2.1704 |

Croston SBA reduced held-out WAPE by approximately **20.9% relative to seasonal naive**, across 75,000 held-out observations. WAPE is forecast error, not an accuracy percentage. Absolute errors remain substantial, particularly for intermittent demand.

### 🧪 Adaptive crisis experiments

MED-001 · 14-day horizon · INR 10,000 procurement budget.

| Demand stress | Baseline unmet units | Intervention unmet units | Unmet units avoided | Procurement cost |
|---|---:|---:|---:|---:|
| 1× | 503.57 | 7.80 | 495.77 | INR 1,584.00 |
| 2× | 1,734.25 | 82.17 | 1,652.08 | INR 5,331.20 |
| 3× | 3,000.58 | 197.29 | 2,803.29 | INR 9,004.80 |

At 2× demand, the simulated intervention reduced unmet units by approximately **95.3%** relative to the no-new-receipts baseline. This assumes proposed procurement arrives successfully; it is not evidence of real hospital impact or savings. Transport is excluded from the procurement budget.

The benchmark also isolated FAC-HSP-01, blocking 30 directed routes connected to 14 facilities. Local stock remained usable. Budget and inventory-conservation checks were part of the benchmark workflow.

## 🎬 Demonstration guide

1. Open the [live workspace](https://mednexus-zww3.onrender.com/) and sign in or create an account. Email confirmation may be required; allow time for Render cold start.
2. Open NEXUS and inspect a facility in the geographic or 3D view.
3. Use ORACLE to inspect forecast uncertainty and shortage evidence.
4. Open FLUX and compare multi-medicine allocations under a fixed budget.
5. Ask CORTEX to simulate 2× demand stress and review intervention evidence.
6. Inspect SENTINEL and AXIOM to explain the decision and its limitations.

<a name="run-locally"></a>

## 🚀 Run locally

Prerequisites: Python 3.12, Node.js, npm and Git. The computational workflow requires no paid AI API. The frontend uses the configured Supabase project for authentication; an internet connection and valid account are needed for sign-in.

```powershell
git clone https://github.com/oishipaul45-engineer/MEDNEXUS.git
cd MEDNEXUS/backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.data_engine.cli --preset demo --seed 42 --validate
.\.venv\Scripts\python.exe -m app.modules.predictive_stockout.cli --mode demo --seed 42
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18000
```

In another terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Workspace: `http://127.0.0.1:5173` · API docs: `http://127.0.0.1:18000/docs`.

For research-scale experiments, use `--preset research` and `--mode research` in the generation and training commands. Generated databases, trained models, virtual environments and dependencies are excluded from Git. The Docker build regenerates demo artifacts.

<a name="api-reference"></a>

## 🔌 API reference

Base URL: `/api/v1` (local port 18000 or the live Render origin).

| GET endpoint | Purpose |
|---|---|
| `/health` | API health |
| `/dataset/status` | Dataset metadata |
| `/models/evaluation` | Forecast evaluation |
| `/risk/network?horizon_days=14&limit=5` | Network risk ranking |
| `/forecasts/medicine/FAC-HSP-01/MED-001?horizon_days=14` | Pair forecast |
| `/forecasts/explain/FAC-HSP-01/MED-001?horizon_days=14` | Forecast evidence |
| `/intelligence/medicine/MED-001?horizon_days=14` | Supply plan |
| `/intelligence/joint?medicines=MED-001,MED-002&budget=10000` | Shared allocation |
| `/intelligence/parallel/MED-001?surge=1.5` | Original counterfactual replay |
| `/intelligence/adaptive/MED-001?surge=2&budget=10000` | Adaptive crisis plan |

```python
import json
from urllib.request import urlopen

url = ('http://127.0.0.1:18000/api/v1/intelligence/adaptive/'
       'MED-001?horizon_days=14&surge=2&budget=10000')
with urlopen(url, timeout=90) as response:
    result = json.load(response)
assert result['procurement_cost'] <= 10000
assert abs(result['intervention_ledger']['conservation_residual']) < 0.001
print('Simulated unmet units avoided:', result['avoided'])
```

## 🛡️ Validation and responsible use

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ../frontend
npm ci
npm run build
```

Targeted tests cover shared allocation constraints, inventory conservation, external CSV validation and cache behavior. The external CSV validator checks aggregate records without importing them into the operational database. A full post-upgrade security audit and independent real-world validation are not established.

- Frontend authentication does not by itself protect the public research API. No patient records should be submitted.
- Short-lived caching may temporarily retain older model results after retraining.
- Joint allocation uses existing candidate proposals; crisis allocation is greedy, not globally optimal.
- Supplier arrivals and fresh shelf life are assumptions, not guarantees.
- Render free-tier cold starts and computational latency can affect the demo.
- All operational recommendations require qualified human review.

## 📚 Technical documentation

[Architecture](docs/ARCHITECTURE.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Data generation](docs/DATA_GENERATION_METHODOLOGY.md) · [Forecasting methodology](docs/FORECASTING_METHODOLOGY.md) · [Model card](docs/MODEL_CARD.md) · [Final benchmark](docs/final-benchmark.json)

---

<div align="center">

**MEDNEXUS — Anticipate shortages. Understand uncertainty. Act with evidence.**

Built for PromptWars × Technical Community University.

[Explore MEDNEXUS](https://mednexus-zww3.onrender.com/) · [Source code](https://github.com/oishipaul45-engineer/MEDNEXUS)

</div>
