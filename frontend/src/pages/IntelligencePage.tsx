import { JointAllocation } from "./JointAllocation";
import { DecisionPassport } from "./DecisionPassport";
import { ParallelReality } from "./ParallelReality";
import { LivingSector } from "./LivingSector";
import { useEffect, useState } from "react";
import { motion } from "motion/react";
import {
  Activity,
  ArrowUpRight,
  FlaskConical,
  ShieldCheck,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  Line,
  ComposedChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  BarChart,
  Bar,
} from "recharts";
import { apiClient } from "../services/apiClient";
import type { AppRouteId } from "../components/EditorialPrimitives";
import type {
  FacilityRecord,
  MedicineRecord,
  MedicineForecastResponse,
  PredictionExplanationResponse,
  ExpiryBatchInfo,
  CrisisScenarioRecord,
  RiskItemRecord,
  ModelEvaluationResponse,
  SupplierRecord,
} from "../types/api";
import "./intelligence.css";
type Plan = {
  medicine_name: string;
  forecast_origin: string;
  solver_status: string;
  summary: Record<string, number>;
  facilities: {
    facility_id: string;
    facility_name: string;
    available_units: number;
    protected_stock: number;
    transferable_surplus: number;
    expected_unmet_without_receipts: number;
  }[];
  transfers: {
    batch_id: string;
    source_facility_id: string;
    destination_facility_id: string;
    quantity: number;
    arrival_day: number;
    transport_cost_inr: number;
    reason: string;
  }[];
  procurement: {
    facility_id: string;
    supplier_id: string;
    recommended_order_units: number;
    lead_time_days: number;
    supplier_reliability: number;
    estimated_cost_inr: number;
    requires_urgent_review: boolean;
  }[];
  limitations: string[];
};
const num = (v: number | undefined) =>
  v == null
    ? "Ã¢â‚¬â€"
    : v.toLocaleString("en-IN", { maximumFractionDigits: 1 });
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const money = (v: number) => `Ã¢â€šÂ¹${num(v)}`;
const titles: Record<string, [string, string, string]> = {
  future: ["02", "Predict the", "unseen."],
  expiry: ["03", "Every dose", "matters."],
  redistribution: ["04", "Move medicine.", "Not risk."],
  procurement: ["05", "Prepare for", "tomorrow."],
  crisis: ["06", "When the system", "is tested."],
  decision: ["07", "Evidence into", "action."],
  impact: ["08", "Science,", "not promises."],
};
function Metric({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="ix-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </div>
  );
}
function Table({
  heads,
  rows,
}: {
  heads: string[];
  rows: (string | number)[][];
}) {
  return (
    <div className="ix-table-wrap">
      <table>
        <thead>
          <tr>
            {heads.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p className="ix-note">No matching records.</p>}
    </div>
  );
}
export function IntelligencePage({
  route,
  facility,
  medicine,
  onSelect,
}: {
  route: AppRouteId;
  facility: string;
  medicine: string;
  onSelect: (f: string, m: string) => void;
}) {
  const [fs, setFs] = useState<FacilityRecord[]>([]),
    [ms, setMs] = useState<MedicineRecord[]>([]),
    [sup, setSup] = useState<SupplierRecord[]>([]);
  const [h, setH] = useState(14),
    [forecast, setForecast] = useState<MedicineForecastResponse | null>(null),
    [explain, setExplain] = useState<PredictionExplanationResponse | null>(
      null,
    ),
    [plan, setPlan] = useState<Plan | null>(null),
    [expiry, setExpiry] = useState<ExpiryBatchInfo[]>([]),
    [scenarios, setScenarios] = useState<CrisisScenarioRecord[]>([]),
    [risks, setRisks] = useState<RiskItemRecord[]>([]),
    [evaluation, setEvaluation] = useState<ModelEvaluationResponse | null>(
      null,
    ),
    [scenario, setScenario] = useState(""),
    [busy, setBusy] = useState(true),
    [error, setError] = useState(""),
    [catalogError, setCatalogError] = useState(""),
    [evidenceError, setEvidenceError] = useState("");
  useEffect(() => {
    const c = new AbortController();
    Promise.all([
      apiClient.getFacilities(50, 0, c.signal),
      apiClient.getMedicines(100, 0, c.signal),
      apiClient.getSuppliers(25, 0, c.signal),
    ])
      .then(([f, m, s]) => {
        setFs(f.items);
        setMs(m.items);
        setSup(s.items);
      })
      .catch((e) => {
        if (!c.signal.aborted) setCatalogError(String(e));
      });
    return () => c.abort();
  }, []);
  useEffect(() => {
    const c = new AbortController();
    setBusy(true);
    setError("");
    setEvidenceError("");
    setForecast(null);
    setExplain(null);
    setPlan(null);
    setExpiry([]);
    setRisks([]);
    setEvaluation(null);
    setScenarios([]);
    async function load() {
      switch (route) {
        case "future": {
          const f = await apiClient.getMedicineForecast(
            facility,
            medicine,
            h,
            c.signal,
          );
          if (c.signal.aborted) return;
          setForecast(f);
          try {
            const x = await apiClient.getPredictionExplanation(
              facility,
              medicine,
              h,
              c.signal,
            );
            if (!c.signal.aborted) setExplain(x);
          } catch (e) {
            if (!c.signal.aborted) setEvidenceError(String(e));
          }
          break;
        }
        case "expiry": {
          const x = await apiClient.getExpiryBatches(
            { days_horizon: h, include_expired: false, limit: 150 },
            c.signal,
          );
          if (!c.signal.aborted) setExpiry(x.items);
          break;
        }
        case "redistribution":
        case "procurement": {
          const r = await fetch(
            `/api/v1/intelligence/medicine/${encodeURIComponent(medicine)}?horizon_days=${h}`,
            { signal: c.signal },
          );
          if (!r.ok) throw Error(`Optimization HTTP ${r.status}`);
          const x = (await r.json()) as Plan;
          if (!c.signal.aborted) setPlan(x);
          break;
        }
        case "crisis": {
          const x = await apiClient.getScenarios(c.signal);
          if (!c.signal.aborted) setScenarios(x.items);
          break;
        }
        case "decision": {
          const x = await apiClient.getNetworkRisk(
            { horizon_days: h, limit: 20 },
            c.signal,
          );
          if (!c.signal.aborted) setRisks(x.items);
          break;
        }
        case "impact": {
          const x = await apiClient.getModelEvaluation(c.signal);
          if (!c.signal.aborted) setEvaluation(x);
          break;
        }
      }
    }
    load()
      .catch((e) => {
        if (!c.signal.aborted) setError(String(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy(false);
      });
    return () => c.abort();
  }, [route, facility, medicine, h]);
  const name = (id: string) =>
    fs.find((f) => f.facility_id === id)?.name.replace("[SIMULATED] ", "") ??
    id;
  const t = titles[route] ?? titles.future;
  const selectedScenario =
    scenarios.find((s) => s.scenario_id === scenario) ?? scenarios[0];
  const points =
    forecast?.daily_trajectory.map((d) => ({
      ...d,
      day: `D${d.day_offset}`,
      band: [
        d.projected_available_inventory_p10,
        d.projected_available_inventory_p90,
      ],
    })) ?? [];
  return (
    <motion.main
      className={`ix-page ix-${route}`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45 }}
    >
      <header className="ix-heading">
        <div>
          <div className="ix-kicker">
            MEDNEXUS / {t[0]} / {route.toUpperCase()}
          </div>
          <h1>
            {t[1]} <em>{t[2]}</em>
          </h1>
        </div>
        <div className="ix-stamp">
          <Activity size={25} /> SIMULATED NETWORK
          <br />
          RESEARCH PROTOTYPE
        </div>
      </header>
      {catalogError && <p role="alert">Catalogue: {catalogError}</p>}
      {!["crisis", "impact"].includes(route) && (
        <div className="ix-controls">
          {["future", "redistribution", "procurement"].includes(route) && (
            <label>
              MEDICINE
              <select
                value={medicine}
                onChange={(e) => onSelect(facility, e.target.value)}
              >
                {!ms.some((m) => m.medicine_id === medicine) && (
                  <option>{medicine}</option>
                )}
                {ms.map((m) => (
                  <option key={m.medicine_id} value={m.medicine_id}>
                    {m.generic_name} Ãƒâ€šÃ‚Â· {m.strength}
                  </option>
                ))}
              </select>
            </label>
          )}
          {route === "future" && (
            <label>
              FACILITY
              <select
                value={facility}
                onChange={(e) => onSelect(e.target.value, medicine)}
              >
                {!fs.some((f) => f.facility_id === facility) && (
                  <option>{facility}</option>
                )}
                {fs.map((f) => (
                  <option key={f.facility_id} value={f.facility_id}>
                    {name(f.facility_id)}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            HORIZON
            <select value={h} onChange={(e) => setH(Number(e.target.value))}>
              {[7, 14, 30].map((d) => (
                <option key={d} value={d}>
                  {d} days
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      {busy && (
        <div className="ix-note">
          Computing intelligence from the backendÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦
        </div>
      )}
      {error && (
        <div role="alert" className="ix-note">
          {error}
        </div>
      )}
      <LivingSector
        route={route}
        forecast={forecast}
        expiry={expiry}
        plan={
          plan as unknown as React.ComponentProps<typeof LivingSector>["plan"]
        }
        risks={risks}
        evaluation={evaluation}
        medicine={medicine}
        h={h}
      />
      {forecast && (
        <>
          <div className="ix-forecast-top">
            <section className="ix-risk">
              <div className="ix-kicker">
                STOCKOUT PROBABILITY / {forecast.horizon_days} DAYS
              </div>
              <div className="ix-risk-number">
                {pct(forecast.probability_of_stockout)}
              </div>
              <div className="ix-risk-track">
                <i style={{ width: pct(forecast.probability_of_stockout) }} />
              </div>
              <h2>{forecast.generic_name}</h2>
              <p>{name(forecast.facility_id)}</p>
              <small>
                Forecast origin {forecast.forecast_origin_date} Ãƒâ€šÃ‚Â·{" "}
                {forecast.n_simulations} simulations
              </small>
            </section>
            <div className="ix-metrics">
              <Metric
                label="Available inventory"
                value={num(forecast.current_available_inventory)}
              />
              <Metric
                label="Expected demand"
                value={num(forecast.total_expected_demand)}
              />
              <Metric
                label="Safety stock"
                value={num(forecast.recommended_safety_stock)}
              />
              <Metric
                label="Expected unmet units"
                value={num(forecast.expected_unmet_demand)}
              />
            </div>
          </div>
          <section className="ix-panel">
            <div className="ix-kicker">01 / INVENTORY TRAJECTORY</div>
            <h2>Stock through time.</h2>
            <div className="ix-chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points}>
                  <CartesianGrid stroke="#dedbd2" vertical={false} />
                  <XAxis dataKey="day" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area
                    dataKey="band"
                    name="P10Ã¢â‚¬â€œP90 inventory"
                    fill="#315B4C"
                    fillOpacity={0.16}
                    stroke="none"
                  />
                  <Line
                    dataKey="projected_available_inventory_p50"
                    name="Median inventory"
                    stroke="#315B4C"
                    strokeWidth={3}
                    dot={false}
                  />
                  <Line
                    dataKey="expected_daily_demand"
                    name="Daily demand"
                    stroke="#E94328"
                    strokeWidth={2}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <p className="ix-note">
              Includes simulated replenishment. Estimated stockout date:{" "}
              {forecast.estimated_stockout_date ?? "Not estimated"}. This is not
              a guaranteed event.
            </p>
          </section>
          <section className="ix-panel">
            <h2>Demand uncertainty.</h2>
            <div className="ix-chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={points.map((p) => ({
                    ...p,
                    range: [p.lower_daily_demand, p.upper_daily_demand],
                  }))}
                >
                  <XAxis dataKey="day" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area
                    dataKey="range"
                    name="Demand interval"
                    fill="#E94328"
                    fillOpacity={0.18}
                    stroke="none"
                  />
                  <Line
                    dataKey="expected_daily_demand"
                    name="Expected demand"
                    stroke="#E94328"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </section>
        </>
      )}
      {evidenceError && (
        <p className="ix-note">Explanation unavailable: {evidenceError}</p>
      )}
      {explain && (
        <section className="ix-panel ix-dark">
          <div className="ix-kicker">02 / EXPLAINABLE INTELLIGENCE</div>
          <h2>Why this prediction?</h2>
          {explain.predictive_associations.map((s, i) => (
            <p key={i}>
              <ArrowUpRight size={15} /> {s}
            </p>
          ))}
          <small>{explain.epistemic_note}</small>
        </section>
      )}
      {route === "expiry" && !busy && !error && (
        <>
          <div className="ix-metrics">
            <Metric
              label="Returned batches"
              value={num(expiry.length)}
              note="Up to 150 records"
            />
            <Metric
              label="Available units in results"
              value={num(expiry.reduce((s, b) => s + b.available_qty, 0))}
            />
            <Metric
              label="Exposure in results"
              value={money(expiry.reduce((s, b) => s + b.at_risk_value_inr, 0))}
              note="Not confirmed waste"
            />
          </div>
          <section className="ix-panel">
            <h2>Batch expiry timeline.</h2>
            <div className="ix-batches">
              {[...expiry]
                .sort((a, b) => a.days_to_expiry - b.days_to_expiry)
                .slice(0, 24)
                .map((b) => (
                  <div key={b.batch_id}>
                    <span>
                      {b.generic_name}
                      <small>
                        {name(b.facility_id)} Ãƒâ€šÃ‚Â· {b.batch_code}
                      </small>
                    </span>
                    <div className="ix-batch-track">
                      <i
                        style={{
                          width: `${Math.max(0, Math.min(100, (b.days_to_expiry / h) * 100))}%`,
                        }}
                      />
                    </div>
                    <strong>{b.days_to_expiry}d</strong>
                  </div>
                ))}
            </div>
            <Table
              heads={["Batch", "Medicine", "Expiry", "Units", "Exposure"]}
              rows={expiry.map((b) => [
                b.batch_code,
                b.generic_name,
                b.expiry_date,
                b.available_qty,
                money(b.at_risk_value_inr),
              ])}
            />
          </section>
        </>
      )}
      {plan && (
        <>
          <div className="ix-metrics">
            <Metric
              label="Proposed transfer units"
              value={num(plan.summary.proposed_transfer_units)}
            />
            <Metric
              label="Proposed purchase units"
              value={num(plan.summary.recommended_procurement_units)}
            />
            <Metric
              label="Transport cost"
              value={money(plan.summary.transport_cost_inr)}
            />
          </div>
          <section className="ix-panel">
            <div className="ix-kicker">
              {plan.medicine_name} / {plan.forecast_origin} /{" "}
              {plan.solver_status}
            </div>
            <h2>
              {route === "redistribution"
                ? "Proposed corridors."
                : "Supplier orders for review."}
            </h2>
            {route === "redistribution" ? (
              <>
                {!plan.transfers.length && (
                  <p className="ix-note">
                    No transfer proposals under current constraints. Donor stock
                    protection takes priority.
                  </p>
                )}
                {plan.transfers.map((r, i) => (
                  <div className="ix-transfer" key={i}>
                    <strong>{name(r.source_facility_id)}</strong>
                    <div className="ix-route-line">
                      <span>{r.quantity} units</span>
                      <ArrowUpRight />
                    </div>
                    <strong>{name(r.destination_facility_id)}</strong>
                    <small>
                      {r.reason} Ãƒâ€šÃ‚Â· arrival day {r.arrival_day} Ãƒâ€šÃ‚Â·{" "}
                      {money(r.transport_cost_inr)}
                    </small>
                  </div>
                ))}
                <Table
                  heads={[
                    "Facility",
                    "Available",
                    "Protected",
                    "Transferable",
                    "Unmet without receipts",
                  ]}
                  rows={plan.facilities.map((f) => [
                    name(f.facility_id),
                    f.available_units,
                    num(f.protected_stock),
                    f.transferable_surplus,
                    num(f.expected_unmet_without_receipts),
                  ])}
                />
              </>
            ) : (
              <Table
                heads={[
                  "Facility",
                  "Supplier",
                  "Units",
                  "Lead time",
                  "Reliability",
                  "Cost",
                  "Review",
                ]}
                rows={plan.procurement.map((p) => [
                  name(p.facility_id),
                  sup.find((s) => s.supplier_id === p.supplier_id)?.name ??
                    p.supplier_id,
                  p.recommended_order_units,
                  `${p.lead_time_days}d`,
                  pct(p.supplier_reliability),
                  money(p.estimated_cost_inr),
                  p.requires_urgent_review ? "URGENT" : "Routine",
                ])}
              />
            )}
          </section>
          <section className="ix-panel ix-dark">
            <h2>
              <ShieldCheck /> Operational boundaries
            </h2>
            {plan.limitations.map((s) => (
              <p key={s}>{s}</p>
            ))}
          </section>
        </>
      )}
      {route === "crisis" && selectedScenario && (
        <div className="ix-crisis-grid">
          <div>
            {scenarios.map((s) => (
              <button
                className={`ix-scenario ${selectedScenario.scenario_id === s.scenario_id ? "chosen" : ""}`}
                key={s.scenario_id}
                onClick={() => setScenario(s.scenario_id)}
              >
                {s.code}
                <strong>{s.name}</strong>
                <small>{s.severity}</small>
              </button>
            ))}
          </div>
          <section className="ix-panel ix-dark">
            <FlaskConical size={40} />
            <h2>{selectedScenario.name}</h2>
            <p>{selectedScenario.description}</p>
            <Metric
              label="Duration"
              value={`${selectedScenario.duration_days} days`}
            />
            <p>Zones: {selectedScenario.affected_zones.join(", ")}</p>
            <p>Categories: {selectedScenario.affected_categories.join(", ")}</p>
            <p className="ix-note">
              Scenario catalogue for reference. Use the experimental stress
              replay below; catalogue scenarios are not automatically applied.
            </p>
          </section>
        </div>
      )}
      {route === "decision" && !busy && !error && (
        <DecisionPassport risks={risks} h={h} onSelect={onSelect} />
      )}
      {route === "decision" && !busy && !error && (
        <section className="ix-panel">
          <h2>Priority queue.</h2>
          {risks.map((r) => (
            <div
              className="ix-decision"
              key={`${r.facility_id}-${r.medicine_id}`}
            >
              <span className="ix-kicker">
                #{r.rank} / {r.risk_tier}
              </span>
              <div>
                <strong>{r.generic_name}</strong>
                <small>{name(r.facility_id)}</small>
              </div>
              <strong>{pct(r.probability_of_stockout)}</strong>
              <span>{num(r.expected_unmet_demand)} unmet units</span>
              <button onClick={() => onSelect(r.facility_id, r.medicine_id)}>
                Select case <ArrowUpRight size={14} />
              </button>
            </div>
          ))}
          <p className="ix-note">
            Selecting a case updates the forecast selection. Human review is
            required.
          </p>
        </section>
      )}
      {evaluation && (
        <>
          <div className="ix-metrics">
            <Metric
              label="Selected model"
              value={evaluation.selected_model_name}
            />
            <Metric
              label="Held-out interval coverage"
              value={pct(
                evaluation.test_report.quantile_uncertainty.overall
                  .coverage_80pct,
              )}
            />
            <Metric label="Dataset" value={evaluation.dataset_preset} />
          </div>
          <section className="ix-panel">
            <h2>Benchmark the intelligence.</h2>
            <p>WAPE Ã¢â‚¬â€ lower is better. Not prediction accuracy.</p>
            <div className="ix-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={Object.entries(evaluation.validation_report.models).map(
                    ([model, v]) => ({
                      model,
                      validation: v.overall.wape,
                      test: evaluation.test_report.models[model]?.overall.wape,
                    }),
                  )}
                >
                  <CartesianGrid vertical={false} />
                  <XAxis dataKey="model" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="validation" fill="#315B4C" />
                  <Bar dataKey="test" fill="#E94328" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <Table
              heads={["Model", "Test WAPE", "MAE", "RMSE", "MASE"]}
              rows={Object.entries(evaluation.test_report.models).map(
                ([m, v]) => [
                  m,
                  pct(v.overall.wape),
                  num(v.overall.mae),
                  num(v.overall.rmse),
                  num(v.overall.mase ?? undefined),
                ],
              )}
            />
          </section>
        </>
      )}
      {route === "redistribution" && <JointAllocation />}
      {route === "crisis" && (
        <ParallelReality key={medicine} medicine={medicine} />
      )}
      <footer className="ix-footer">
        MEDNEXUS / SYNTHETIC DATA / HUMAN SUPERVISION REQUIRED
      </footer>
    </motion.main>
  );
}
