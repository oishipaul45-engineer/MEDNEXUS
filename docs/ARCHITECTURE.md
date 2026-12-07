# MEDNEXUS System Architecture

## 1. Architectural Principles
- **Separation of Concerns:** Typed React/TypeScript client communicates over versioned REST endpoints (`/api/v1/*`) with a modular FastAPI backend backed by native `sqlite3` and `joblib` model bundles.
- **Windows-Safe Zero-Cost Local Stack:** Python 3.12 (`backend/.venv`) with NumPy, SciPy (`scipy.optimize.milp` reserved for Phase 4+ optimization), scikit-learn (`n_jobs=1`), `joblib`, native `sqlite3`, and FastAPI. No Pandas, SQLAlchemy, or OR-Tools.
- **Repository Footprint Discipline:** All runtime artifacts, virtual environments, node packages, SQLite databases (`backend/data/*.db`), and trained model binaries (`backend/trained_models/*.joblib`) are excluded via `.gitignore` to keep the Git repository under 5 MB.
- **Scientific Integrity:** Zero fabricated forecasts before training (`HTTP 409`), zero future data leakage, strict chronological rolling-origin evaluation, and explicit separation of predictive associations vs. causal inventory accounting.

## 2. Module Status
1. **Predictive Stockout Intelligence** (`predictive_stockout`) — **Active (Phase 3)**
2. **Explainable AI Decision Intelligence** (`explainable_ai`) — **Active (Phase 3)**
3. **Batch-Level Expiry Intelligence** (`batch_expiry`) — Planned
4. **Constrained Medicine Redistribution** (`constrained_redistribution`) — Planned
5. **Intelligent Procurement Planning** (`intelligent_procurement`) — Planned
6. **Interactive Healthcare Digital Twin** (`digital_twin`) — Planned
7. **Crisis Simulation Lab** (`crisis_simulation`) — Planned
8. **Counterfactual Intelligence** (`counterfactual`) — Planned
9. **Scientific Benchmarking and Impact Analysis** (`scientific_benchmarking`) — Planned

## 3. Detailed Technical Documentation
- [Data Dictionary](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/DATA_DICTIONARY.md)
- [Data Generation Methodology](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/DATA_GENERATION_METHODOLOGY.md)
- [Forecasting Methodology](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/FORECASTING_METHODOLOGY.md)
- [Model Card](file:///c:/Users/Oishi/OneDrive/Desktop/MEDNEXUS/docs/MODEL_CARD.md)
