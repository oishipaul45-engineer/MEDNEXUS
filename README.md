# MEDNEXUS

**AI-Powered Predictive Medicine Supply Intelligence Platform & Interactive Healthcare Digital Twin**

> **Research Prototype Notice:** MEDNEXUS is a simulated research prototype using synthetic healthcare supply-chain data. It is **not** a clinically validated operational system.

## Mission
Prevent essential medicine shortages before they occur through predictive analytics, batch-level expiry intelligence, constrained medicine redistribution, intelligent procurement planning, and counterfactual crisis simulations.

## Current Status: Phase 3 (Predictive Stockout Intelligence & Probabilistic Forecasting)
- **Phase 1 (Preserved):** Repository structure, Python 3.12 `backend/.venv`, FastAPI + CORS (`8000`), React + Vite + TypeScript minimal status client (`5173`), Windows startup scripts, `/api/v1/health`.
- **Phase 2 (Preserved):** Deterministic synthetic Kolkata healthcare network (`25` simulated facilities, `100` essential medicines, `10` suppliers, `258` routes, `6` crisis scenarios, batch FEFO inventory, normalized native SQLite persistence, scientific validator).
- **Phase 3 (Active):** Leakage-safe 42-feature engineering, global multi-horizon forecasting (`RandomForestRegressor`, `HistGradientBoostingRegressor`, Quantile `HistGradientBoostingRegressor` $q_{10}/q_{50}/q_{90}$) vs `SeasonalNaive` and `Croston-SBA`, rolling-origin evaluation, Monte Carlo FEFO stockout simulation (`7d/14d/30d`), deterministic explainability, and configurable network risk prioritization.

## Documentation
- [System Architecture](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/ARCHITECTURE.md)
- [Data Dictionary](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/DATA_DICTIONARY.md)
- [Data Generation Methodology](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/DATA_GENERATION_METHODOLOGY.md)
- [Forecasting Methodology](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/FORECASTING_METHODOLOGY.md)
- [Model Card](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/MODEL_CARD.md)

## Setup, Training & Verification (Windows)

### 1. Generate Dataset (Demo or Research)
From `backend/`:
```cmd
.venv\Scripts\python.exe -m app.data_engine.cli --preset demo --seed 42 --validate
.venv\Scripts\python.exe -m app.data_engine.cli --preset research --seed 42 --validate
```

### 2. Train & Evaluate Forecasting Models
From `backend/`:
```cmd
.venv\Scripts\python.exe -m app.modules.predictive_stockout.cli --mode demo --seed 42
.venv\Scripts\python.exe -m app.modules.predictive_stockout.cli --mode research --seed 42
```

### 3. Run Automated Scientific & API Tests
From `backend/`:
```cmd
.venv\Scripts\python.exe -m pytest -v
```

### 4. Phase 3 REST API Endpoints (`/api/v1`)
- `GET /models/status`, `POST /models/train`, `GET /models/jobs/{job_id}`, `GET /models/evaluation`
- `GET /forecasts/medicine/{facility_id}/{medicine_id}?horizon_days=14`
- `GET /forecasts/uncertainty/{facility_id}/{medicine_id}?horizon_days=14`
- `GET /forecasts/explain/{facility_id}/{medicine_id}?horizon_days=14`
- `GET /risk/facility/{facility_id}`, `GET /risk/network`
