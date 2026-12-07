# MEDNEXUS
### Predictive medicine supply intelligence

A research-oriented decision-support prototype for anticipating medicine shortages, expiry exposure and supply interventions. All included facility and demand records are simulated. No orders are executed automatically.

![Network study](frontend/public/studies/twin.jpg)

## Architecture

```mermaid
flowchart LR
 A[Seeded synthetic inventory] --> B[SQLite batch and demand ledger]
 B --> C[Temporal forecasting and uncertainty]
 C --> D[Monte Carlo stockout risk]
 C --> E[FEFO and MILP redistribution]
 E --> F[Shared capacity and budget allocation]
 F --> G[Counterfactual replay]
 D --> H[React digital twin]
 G --> H
 H --> I[Human review]
```

## Reproduce locally (Windows PowerShell)

Use Python 3.12 and Node.js. From the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.data_engine.cli --preset demo --seed 42 --validate
.\.venv\Scripts\python.exe -m app.modules.predictive_stockout.cli --mode demo --seed 42
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18000
```

In another terminal from the root:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. API schema: http://127.0.0.1:18000/docs. Generated databases and trained models are excluded from Git.

## Evidence

The demo preset generates 225,000 daily records; the research preset generates 912,500, across 25 simulated facilities and 100 medicines. Research validation WAPE was 0.6662 for histogram gradient boosting versus 0.8666 for seasonal naive (23.1% relative reduction); held-out WAPE was 0.6960. These are forecasting errors, not clinical accuracy. In one 1.5x demand replay, fulfilled units rose from 800.14 to 1298.66, with conservation residuals below 1e-9. A three-medicine allocation spent INR 9996.34 of INR 10000. These are synthetic demonstrations, not measured healthcare outcomes.

## API examples

- `/api/v1/risk/network?horizon_days=14&limit=5`
- `/api/v1/intelligence/medicine/MED-001?horizon_days=14`
- `/api/v1/intelligence/parallel/MED-001?horizon_days=14&surge=1.5`
- `/api/v1/intelligence/joint?medicines=MED-001,MED-002,MED-003&horizon_days=14&budget=10000`

## External data readiness

[CSV template](docs/inventory-template.csv) supports aggregate daily inventory validation. From backend run `python -m app.modules.supply_intelligence.import_validation ../docs/inventory-template.csv` using the project virtual environment. Validation is read-only; it does not replace the simulation database or retrain models. Do not include patient identifiers. Production integration requires facility and medicine mapping, batch expiry records, historical continuity checks and expert validation.

## Tests and limitations

Run `python -m pytest -q` in the backend virtual environment. With the server running, execute `scripts/verify-final.ps1` from the root for live budget and conservation checks. Single-medicine redistribution uses MILP; joint allocation is conservative priority-based, not globally optimal. Procurement budgets exclude transport. Crisis replay assumes successful proposed arrivals and does not reoptimize under surge. Human review is required. Not for clinical use.

## Technical documentation

[Architecture](docs/ARCHITECTURE.md) | [Data dictionary](docs/DATA_DICTIONARY.md) | [Generation methodology](docs/DATA_GENERATION_METHODOLOGY.md) | [Forecasting](docs/FORECASTING_METHODOLOGY.md) | [Model card](docs/MODEL_CARD.md)