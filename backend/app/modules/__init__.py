"""Registry of MEDNEXUS intelligence modules."""

PLANNED_MODULES: tuple[dict[str, str], ...] = (
    {"id": "predictive_stockout", "name": "Predictive Stockout Intelligence", "phase_status": "active"},
    {"id": "batch_expiry", "name": "Batch-Level Expiry Intelligence", "phase_status": "active"},
    {"id": "constrained_redistribution", "name": "Constrained Medicine Redistribution", "phase_status": "active"},
    {"id": "intelligent_procurement", "name": "Intelligent Procurement Planning", "phase_status": "active"},
    {"id": "explainable_ai", "name": "Explainable AI Decision Intelligence", "phase_status": "active"},
    {"id": "digital_twin", "name": "Interactive Healthcare Digital Twin", "phase_status": "active"},
    {"id": "crisis_simulation", "name": "Crisis Simulation Lab", "phase_status": "active"},
    {"id": "counterfactual", "name": "Counterfactual Intelligence", "phase_status": "active"},
    {"id": "scientific_benchmarking", "name": "Scientific Benchmarking and Impact Analysis", "phase_status": "active"},
)
