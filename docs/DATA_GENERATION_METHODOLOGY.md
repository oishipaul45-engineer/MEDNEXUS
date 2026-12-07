# MEDNEXUS Synthetic Data Generation Methodology

> **IMPORTANT DISCLAIMER — SYNTHETIC vs. REAL CLINICAL RECORDS:**  
> Every dataset produced by MEDNEXUS is **100% synthetic** and generated procedurally using seeded pseudo-random processes (`numpy.random.PCG64`). Although facility tiers, Kolkata geographic zones, essential medicine names, and seasonal epidemiological patterns are inspired by public health supply-chain structures, **no real hospital inventories, patient encounters, procurement invoices, or clinical outcomes are used or represented**.

---

## 1. Design Goals
1. **Exact Determinism:** Using `np.random.Generator(np.random.PCG64(seed))` and a fixed reference start date (`2025-01-01`), identical `(preset, seed)` inputs reproduce bit-for-bit identical tables in SQLite.
2. **Exact Inventory Conservation:** Every facility-medicine-day enforces:
   $$\text{Closing}_t = \text{Opening}_t + (\text{SupplierReceipts}_t + \text{IncomingTransfers}_t) - \text{Fulfilled}_t - \text{Expired}_t - \text{OutgoingTransfers}_t$$
   and $\text{Opening}_{t+1} = \text{Closing}_t$, with all quantities represented as non-negative integers (`int64`).
3. **Zero Future Information Leakage:** Replenishment decisions on day $t$, FEFO consumption, inter-facility transfers, and `near_expiry_qty` depend exclusively on state and demand observed up to day $t$.
4. **Dual Presets:**
   - `demo`: `25 × 100 × 90 = 225,000` daily facility-medicine records (fast iteration & live demonstration).
   - `research`: `25 × 100 × 365 = 912,500` daily facility-medicine records (full annual cycle).
   - Neither preset is auto-generated on FastAPI startup.

---

## 2. Structural Network Generation
- **Facilities (25 across Kolkata):**
  - 3 Medical Warehouses (Central, North, South Kolkata) acting as primary storage hubs with cold-chain & ultra-cold capability.
  - 8 Hospitals (tertiary/secondary/specialty) with bed capacities `350–850` and throughput `620–1,450` patients/day.
  - 7 Community Health Centres (CHCs) with `30–50` beds and `165–240` patients/day.
  - 7 Primary Health Centres (PHCs) with `8–12` beds and `70–95` patients/day.
  - 20 facilities are cold-chain capable (`2°C–8°C`); 5 smaller CHCs/PHCs are ambient-only to enforce realistic storage compatibility constraints.
- **Medicines (100 Essential Items):**
  - Covers 12 therapeutic categories with VED criticality (`vital`, `essential`, `necessary`), storage requirements (`ambient`, `controlled_ambient_15_25c`, `refrigerated_2_8c`), shelf lives (`180–1,095` days), simulated INR unit costs, and base replenishment lead times.
- **Transportation Network:**
  - Directed corridors connecting warehouses $\leftrightarrow$ warehouses, warehouses $\rightarrow$ all clinical facilities, hospitals $\leftrightarrow$ hospitals (within `9 km` or same zone), hospitals $\leftrightarrow$ nearby CHCs, and CHCs $\leftrightarrow$ nearby PHCs.
  - Distances combine Haversine great-circle distance with a stochastic urban road tortuosity factor (`1.28–1.48`), urban speed (`16–25 km/h`), cold-chain vehicle compatibility, daily throughput caps, and baseline route availability.

---

## 3. Demand Generation Model
For each day $t$, facility $f$, and medicine $m$, expected demand $\lambda_{t,f,m}$ combines:
1. **Facility Capacity Scaling:** Proportional to `daily_patient_throughput / 850` for clinical sites (or `0.40` institutional dispatch baseline for warehouses), zeroed for `refrigerated_2_8c` items at non-cold-chain sites.
2. **Medicine Baseline & Form Factor:** Oral tablets/IV bags carry higher unit volume than high-cost specialty injectables/vaccines.
3. **Weekly Seasonality:** Day-of-week profile capturing weekday OPD load and lower Sunday clinic throughput (while hospital emergency/inpatient demand remains steady).
4. **Annual Seasonality:** Category-aligned cosine waves:
   - Monsoon peak (~Aug) for antimalarials, antibiotics, and GI therapies.
   - Winter peak (~Jan) for respiratory and cardiovascular demand.
   - Late-summer peak (~May) for IV fluids & electrolytes.
5. **Crisis Scenario Surges:** Bell-shaped demand multipliers applied during `SCN-OUTBREAK` and `SCN-SURGE`, plus sustained pressure in `SCN-SHORTAGE`.
6. **Intermittent Demand & Overdispersion:** A Bernoulli zero-inflation gate captures sporadic demand at smaller CHCs/PHCs, followed by a Gamma-Poisson mixture ($\text{shape} = 6.0$) to generate realistic count overdispersion.

---

## 4. Daily Batch-Level Operations (FEFO)
Each day $t$ executes sequentially:
1. **Start-of-Day Snapshot & Expiry:** Record `opening_qty` across active batches; expire any batch where `expiry_day <= t`, logging negative `EXPIRY` ledger movements and zeroing batch quantities.
2. **Receipts:** Process supplier deliveries arriving on day $t$ (creating new batches with realistic manufacturing age) plus scenario-driven short-dated overstock push on the `SCN-EXPIRY` onset day.
3. **Intra-City Transfers:** Warehouses transfer `available_qty` (FEFO) to low-stock clinical facilities along available, cold-chain-compatible routes (respecting `SCN-TRANSPORT` corridor blocks), preserving original `manufacturing_date` and `expiry_date`.
4. **Demand Fulfillment:** Consume `available_qty` in strict FEFO order (`expiry_date` ascending). Any shortfall is recorded separately in `unmet_demand_qty` (`fulfilled + unmet = demand`). `reserved_qty` is preserved as emergency clinical buffer.
5. **Causal Reordering:** Using ONLY `demand[max(0, t-13) : t+1, f, m]`, if `closing_qty + on_order_qty <= reorder_point`, place a replenishment order with stochastic normal + exponential delay lead times (incorporating `SCN-SUPPLIER` delays and `SCN-SHORTAGE` fill caps).

---

## 5. Assumptions & Limitations
- **Intra-City Same-Day Transfers:** Because simulated Kolkata transfer times are `12–120` minutes, approved inter-facility transfers complete within the same calendar day $t$.
- **Cold-Chain Enforcement:** Facilities lacking `cold_chain_capable = 1` do not stock or dispense `refrigerated_2_8c` medicines; real-world cold-chain excursions/failures at ambient sites are deferred to simulation extensions.
- **Independent Medicine Demand:** Cross-medicine substitution (e.g., substituting Cefotaxime when Ceftriaxone stocks out) is not automatically applied in historical consumption so raw unmet demand remains directly observable for downstream optimization in Phase 3+.
- **Simulated Costs:** INR procurement and dispatch costs are synthetic relative weights intended for algorithmic optimization benchmarking, not real procurement pricing.
