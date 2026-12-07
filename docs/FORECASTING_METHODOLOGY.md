# MEDNEXUS Forecasting Methodology (Phase 3)

> **Research Prototype Disclaimer:** MEDNEXUS is a **simulated research prototype** trained exclusively on procedurally generated synthetic supply-chain data. It is **not** a clinically validated operational medical system and must not be used for real patient care or live hospital procurement decisions.

---

## 1. Problem Formulation & Leakage-Safe Features
We forecast daily total medicine demand $D_{t+h, f, m}$ (using **`demand_qty`**, never `fulfilled_demand_qty` when `unmet_demand_qty > 0` is present) across `2,500` `(facility, medicine)` combinations and horizons $h \in \{1, \dots, 30\}$ days.

At forecast origin $t$, `features.py` constructs **42 strictly causal features** using only observations with $\text{day\_index} \le t$:
- **Lags:** `origin_demand`, `lag_1_demand`, `lag_7_demand`, `lag_14_demand`, `lag_28_demand` (clamped cleanly for short prefixes).
- **Rolling Statistics:** 7-, 14-, and 28-day demand averages, standard deviations, and coefficient of variation (`rolling_cv_14`).
- **Intermittency & Momentum:** `nonzero_freq_28`, `days_since_last_demand`, and `demand_trend_7_28 = rolling_mean_7 - rolling_mean_28`.
- **Historical Consumption & Unmet Pressure:** `fulfilled_ratio_14` and `unmet_sum_14` (kept strictly distinct from demand target).
- **Supplier Reliability & Lead-Time Proxies:** `supplier_reliability_score`, `effective_lead_time_days`, `supplier_delay_probability`, `supplier_mean_delay_days`, plus causal `receipts_count_28` and `days_since_last_receipt`.
- **Facility & Medicine Metadata:** tier, zone, bed capacity, throughput, storage capacity, cold-chain capability, VED criticality, therapeutic category, dosage form, storage regime, shelf life, and unit cost.
- **Target Calendar Cyclical Features (known deterministically):** `horizon_days`, day-of-week `sin`/`cos`, `target_is_sunday`, and day-of-year `sin`/`cos`.

---

## 2. Global Models & Baselines
Instead of fitting 2,500 fragile isolated local models, MEDNEXUS trains **global horizon-conditioned models** alongside standard statistical baselines (`n_jobs=1` for Windows stability):
1. **Seasonal Naive Baseline:** Weekly same-day-of-week lookback (`src_t <= origin_t`).
2. **Croston-SBA Baseline:** Syntetos-Boylan bias-corrected intermittent demand smoothing ($\alpha = 0.15$).
3. **`RandomForestRegressor`:** Global tree ensemble over all 42 causal features.
4. **`HistGradientBoostingRegressor`:** Global histogram gradient-boosted trees (`squared_error`).
5. **Quantile `HistGradientBoostingRegressor`:** Separate global models for $q \in \{0.10, 0.50, 0.90\}$ with post-prediction monotonicity enforcement ($0 \le q_{10} \le q_{50} \le q_{90}$).

---

## 3. Chronological & Rolling-Origin Evaluation
- **No random splits** are ever used. Data is strictly ordered into non-overlapping **Train**, **Validation**, and **Held-Out Test** windows.
- **Rolling-Origin Evaluation:** Multiple sequential forecast origins evaluate horizons $1\text{--}30$ days.
- **Metrics:** MAE, RMSE, WAPE, valid MASE (computed only on positive in-sample denominators), Forecast Bias, Quantile Pinball Loss ($q_{10}, q_{50}, q_{90}$), and empirical 80% Prediction Interval Coverage. MAPE is intentionally avoided because zero-demand observations are common.
- **Model Selection:** The winning point forecaster is chosen strictly on **Validation overall WAPE**, never on the held-out test set.

---

## 4. Probabilistic Stockout Simulation (Monte Carlo FEFO)
For a `(facility, medicine)` pair over horizon $H \in \{7, 14, 30\}$:
1. Active batches are loaded from SQLite with **`reserved_qty` excluded from `available_qty`** (preventing false safety illusions).
2. Reproducible seeded Monte Carlo paths (`PCG64`) draw non-negative daily demand from an asymmetric split-normal distribution calibrated to $(q_{10}, \hat{y}, q_{90})$.
3. Each simulated day applies: (a) deterministic batch expiry (`expiry_offset <= d`), (b) single-counted stochastic supplier arrivals, (c) FEFO consumption (`avail >= 0`), and (d) reorder triggers with stochastic lead-time delays and partial-fill reliability.
4. Outputs include expected daily demand & intervals, projected inventory percentiles ($p_{10}, p_{50}, p_{90}$), stockout probability, expected unmet demand, estimated stockout date, criticality-adjusted safety stock, and days remaining before intervention is required.

---

## 5. Network Risk Prioritization Formula
Each `(facility, medicine)` pair is scored in $[0, 100]$ via normalized configurable weights:
$$\text{RiskScore} = 100 \cdot \left( w_1 P_{\text{stockout}} + w_2 C_{\text{crit}} + w_3 \frac{\ln(1 + E[\text{Unmet}])}{\ln(1 + \max(10, U_{\max}))} + w_4 U_{\text{time}} + w_5 D_{\text{lead}} \right)$$
where $C_{\text{crit}} \in \{1.0\text{ (vital)}, 0.65\text{ (essential)}, 0.35\text{ (necessary)}\}$, $U_{\text{time}} = 1 - \min(1, d_{\text{intervention}} / H)$, and $D_{\text{lead}} = \min(1, (\text{lead\_time} + E[\text{delay}]) / 21)$.
