<div align="center">

<img src="docs/media/readme-banner.webp" alt="MEDNEXUS" width="760" />

# Medicine intelligence, before the shortage.

**Predictive healthcare logistics · Explainable AI · Digital twin · Supply optimization**

[![Python](https://img.shields.io/badge/Python-3.12-B94736?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-Backend-00897B?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![React](https://img.shields.io/badge/React-TypeScript-1769AA?style=for-the-badge&logo=react)](https://react.dev/) [![Three.js](https://img.shields.io/badge/Three.js-Digital_Twin-B94736?style=for-the-badge&logo=threedotjs)](https://threejs.org/)

[Explore the system](#the-eight-intelligence-sectors) · [Scientific evidence](#scientific-evidence) · [Run locally](#run-locally) · [API](#api-reference)

<img src="docs/media/readme-healthcare.webp" width="100%" alt="Care, distribution and medicine in Indian healthcare settings" />

*Illustrative healthcare imagery from the MEDNEXUS design; not photographs of actual partner facilities.*

![Research](https://img.shields.io/badge/RESEARCH-SIMULATED_DATA-b87949?style=flat-square) ![Optimization](https://img.shields.io/badge/OPTIMIZATION-SciPy_MILP-315b4c?style=flat-square) ![Validation](https://img.shields.io/badge/VALIDATION-Inventory_Conservation-873c32?style=flat-square)

</div>

## 🩺 The problem is not simply a lack of medicine.

A hospital can run out of a vital medicine while another facility holds excess inventory. Batches can expire before they are consumed. Procurement can arrive too late. Conventional inventory tools describe these problems after they occur.

MEDNEXUS explores a different approach: forecast demand, quantify shortage risk, identify feasible interventions and compare their simulated consequences before a human decision-maker acts.

> **Research prototype:** All included healthcare facilities, inventories and demand histories are simulated. Recommendations are proposals, not executed orders or clinical advice.

## 📊 The system in numbers

![Facilities](https://img.shields.io/badge/Facilities-25-00897B?style=for-the-badge) ![Medicines](https://img.shields.io/badge/Medicines-100-D1495B?style=for-the-badge) ![Research records](https://img.shields.io/badge/Research_records-912500-4169C1?style=for-the-badge)

| 25 | 100 | 258 | 912,500 |
|:---:|:---:|:---:|:---:|
| Simulated facilities | Medicines | Directed routes | Research daily records |
| **10** | **6** | **42** | **400** |
| Suppliers | Crisis scenarios | Causal forecasting features | Simulations per example stockout forecast |

## 🧭 The eight intelligence sectors

| Intelligence sector | Capability | What it does |
|---|---|---|
| ![NEXUS](https://img.shields.io/badge/01-NEXUS-007F86?style=for-the-badge) | **Digital twin** | Explore facility relationships and medicine risk across the simulated network. |
| ![ORACLE](https://img.shields.io/badge/02-ORACLE-D1495B?style=for-the-badge) | **Predictive intelligence** | Forecast demand and inspect stockout probability and uncertainty. |
| ![CHRONOS](https://img.shields.io/badge/03-CHRONOS-B7791F?style=for-the-badge) | **Expiry intelligence** | Identify expiring batches and potential inventory value exposure. |
| ![FLUX](https://img.shields.io/badge/04-FLUX-00875A?style=for-the-badge) | **Redistribution** | Review feasible transfers and shared multi-medicine allocation. |
| ![ORIGIN](https://img.shields.io/badge/05-ORIGIN-4169C1?style=for-the-badge) | **Procurement** | Inspect proposed orders, supplier reliability and lead times. |
| ![PARADOX](https://img.shields.io/badge/06-PARADOX-C24172?style=for-the-badge) | **Parallel Reality** | Compare baseline and intervention futures under identical demand. |
| ![SENTINEL](https://img.shields.io/badge/07-SENTINEL-5865A8?style=for-the-badge) | **Decision Passport** | Investigate prioritized risks and supporting evidence. |
| ![AXIOM](https://img.shields.io/badge/08-AXIOM-7952B3?style=for-the-badge) | **Scientific evidence** | Inspect model evaluation and experimental limitations. |


## 🧬 Architecture

```mermaid
flowchart TD
 A[Seeded synthetic data engine] --> B[(SQLite inventory and demand ledger)]
 B --> C[Temporal features and rolling-origin evaluation]
 C --> D[Demand forecast and uncertainty]
 D --> E[Monte Carlo stockout risk]
 D --> F[FEFO batch analysis]
 F --> G[Single-medicine MILP]
 G --> H[Joint priority-based allocation]
 H --> I[Conserved counterfactual replay]
 E --> J[FastAPI]
 I --> J
 J --> K[React and Three.js intelligence workspace]
 K --> L[Human review]
 classDef data fill:#e9d6bd,stroke:#a96c42,color:#38251b;
 classDef science fill:#dce9df,stroke:#315b4c,color:#19382c;
 classDef action fill:#f3d9d1,stroke:#873c32,color:#57241e;
 class A,B,C data;
 class D,E,F,G,H,I science;
 class J,K,L action;
```

| Layer | Technology |
|---|---|
| Experience | React, TypeScript, Vite, Three.js, Recharts |
| API | Python, FastAPI, Uvicorn |
| Persistence | SQLite |
| Forecasting | NumPy, scikit-learn, Croston SBA, seasonal naive |
| Optimization | SciPy MILP, conservative joint allocation |
| Validation | pytest, PowerShell live API checks |

## 🔬 Scientific evidence

### Forecasting: chronological evaluation, not random leakage

| Research model | Validation WAPE | Held-out WAPE |
|---|---:|---:|
| Seasonal naive | 86.66% | — |
| Histogram gradient boosting | **66.62%** | 69.60% |
| Croston SBA | — | 68.42% |

Histogram gradient boosting was selected on validation data, reducing WAPE by approximately **23.1% relative to seasonal naive**. Croston performed better on the held-out comparison. WAPE measures forecast error, not clinical accuracy. The demo uses its own selected model.

### Parallel Reality: conserved inventory

Example: MED-001, 14 days, 1.5× demand stress.

| Metric | Baseline | Intervention |
|---|---:|---:|
| Opening units | 815 | 815 |
| New receipts | 0 | 503 |
| Fulfilled units | 800.14 | 1,298.66 |
| Expired units | 0 | 0 |
| Closing units | 14.86 | 19.34 |
| Conservation residual | −8.74e−13 | 7.89e−13 |

**62.3% more fulfilled units in this simulated example**, conditional on proposed arrivals succeeding. This is not a measured real-world benefit.

```text
Opening inventory + external receipts
= fulfilled demand + expiry + closing inventory + in-transit inventory
```

### Joint allocation: shared constraints

A three-medicine example allocated **INR 9,996.34** within an INR 10,000 procurement budget. Eleven proposals totaling 191 units were deferred. No transfers were proposed in this example.

Single-medicine redistribution uses integer optimization with donor, batch, recipient and route constraints. The joint layer conservatively accepts or defers proposals in priority order; it is not a globally optimal joint MILP. Procurement budget excludes transport.

## 🎬 A three-minute demonstration

| Scene | What to demonstrate |
|---|---|
| 01 — NEXUS | Explore the simulated Kolkata network and select a facility. |
| 02 — ORACLE | Inspect a medicine forecast and its uncertainty. |
| 03 — FLUX | Allocate MED-001, MED-002 and MED-003 within a ₹10,000 budget. |
| 04 — PARADOX | Compare baseline and intervention under 1.5× demand. |
| 05 — SENTINEL / AXIOM | Review evidence, conservation and model limitations. |

## ⚡ Run locally

**Prerequisites:** Python 3.12, Node.js and npm, Git. No paid API key is required for the local simulation workflow.

```powershell
git clone https://github.com/oishipaul45-engineer/MEDNEXUS.git
cd MEDNEXUS
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.data_engine.cli --preset demo --seed 42 --validate
.\.venv\Scripts\python.exe -m app.modules.predictive_stockout.cli --mode demo --seed 42
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18000
```

Open another terminal at the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

| Service | URL |
|---|---|
| Intelligence workspace | http://127.0.0.1:5173 |
| Interactive API documentation | http://127.0.0.1:18000/docs |

Generated databases and trained model artifacts are intentionally excluded from version control. To reproduce the larger research dataset, use `--preset research` and `--mode research` in the respective generation and training commands.

## 🔌 API reference

Base URL: `http://127.0.0.1:18000/api/v1`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service health |
| GET | `/dataset/status` | Dataset metadata |
| GET | `/models/evaluation` | Forecast evaluation |
| GET | `/risk/network?horizon_days=14&limit=5` | Network risk ranking |
| GET | `/forecasts/medicine/FAC-HSP-01/MED-001?horizon_days=14` | Pair forecast |
| GET | `/intelligence/medicine/MED-001?horizon_days=14` | Supply plan |
| GET | `/intelligence/parallel/MED-001?horizon_days=14&surge=1.5` | Counterfactual replay |
| GET | `/intelligence/joint?medicines=MED-001,MED-002,MED-003&horizon_days=14&budget=10000` | Shared allocation |

```powershell
Invoke-RestMethod 'http://127.0.0.1:18000/api/v1/intelligence/parallel/MED-001?horizon_days=14&surge=1.5'
```

### Consume the intelligence API in Python

```python
import json
from urllib.request import urlopen

url = ("http://127.0.0.1:18000/api/v1/intelligence/joint"
       "?medicines=MED-001,MED-002,MED-003&horizon_days=14&budget=10000")
with urlopen(url, timeout=60) as response:
    plan = json.load(response)
assert plan["procurement_cost_inr"] <= plan["budget_inr"]
print("Proposed expenditure:", plan["procurement_cost_inr"])
print("Deferred proposals:", len(plan["deferred"]))
```

## 🧪 Validation and reproducibility

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

With the backend running, from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-final.ps1
cd frontend
npm run build
```

Development verification included nine earlier regression tests, two later targeted tests, live zero-budget and INR 10,000 checks, and conservation at 1×, 1.5× and 2× demand. The latest production build succeeded. A full post-upgrade regression run and real-world validation remain outstanding.

## 🛡️ External data readiness and responsible use

The external CSV validator provides read-only aggregate inventory validation; it does not import records into the operational database or retrain models. See `backend/app/modules/supply_intelligence/import_validation.py`. Do not include patient identifiers.

- Synthetic results do not establish clinical effectiveness or hospital deployment readiness.
- Crisis replay assumes successful proposed arrivals and does not reoptimize for surge.
- Shared allocation does not establish global optimality; actual transfers require further scenario testing.
- Real deployment requires verified facility and medicine mapping, supplier certification, data governance, security review and domain expert validation.
- All interventions require human review.

## 📚 Technical documentation

| Document | Focus |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | System structure |
| [Data dictionary](docs/DATA_DICTIONARY.md) | Dataset fields |
| [Generation methodology](docs/DATA_GENERATION_METHODOLOGY.md) | Synthetic data construction |
| [Forecasting methodology](docs/FORECASTING_METHODOLOGY.md) | Temporal modeling |
| [Model card](docs/MODEL_CARD.md) | Model behavior and limitations |

---

<div align="center">

**MEDNEXUS** · Built for predictive medicine supply intelligence.

*Anticipate shortages. Understand uncertainty. Review interventions before acting.*

[MEDNEXUS on GitHub](https://github.com/oishipaul45-engineer/MEDNEXUS)

</div>
