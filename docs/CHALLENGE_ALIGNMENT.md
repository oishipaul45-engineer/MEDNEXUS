# MEDNEXUS — Challenge Alignment

MEDNEXUS is an AI-assisted medicine supply intelligence
platform for proactive healthcare logistics decisions.

## Requirement Traceability

| Challenge requirement | Implementation |
|---|---|
| Predict medicine shortages | Demand forecasting and Monte Carlo stockout estimation |
| Prevent medicine expiry | Batch-level expiry analysis and FEFO simulation |
| Optimize redistribution | Constrained integer allocation |
| Improve procurement | Budget-aware supplier recommendations |
| Explain recommendations | Forecast explanations and Decision Passport |
| Handle disruptions | Adaptive crisis optimization |
| Visualize supply networks | Interactive 3D healthcare digital twin |
| Evaluate effectiveness | Chronological held-out model benchmarks |

## Scientific Evidence

- 25 simulated healthcare facilities.
- 100 medicines.
- 10 suppliers.
- 42 causal forecasting features.
- Chronological validation and held-out evaluation.
- Approximately 20.93% relative held-out WAPE improvement
  over the seasonal naive baseline in the demo benchmark.

## Safety and Responsible AI

- Human review required before implementing recommendations.
- No autonomous physical intervention.
- Inventory conservation and allocation constraints.
- Explicit runtime budget and capacity validation.
- Parameterized database queries.
- Read-only public production API.

## Limitations

All operational data and impact estimates are simulated.
Crisis allocation is heuristic rather than globally optimal.
Procurement arrivals are assumed successful.
The system does not establish real-world clinical effectiveness.

See final-benchmark.json for recorded experimental results.
