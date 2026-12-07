import { useEffect, useState } from "react";
import { ShieldCheck, Download, ArrowUpRight } from "lucide-react";
import { apiClient } from "../services/apiClient";
import type {
  RiskItemRecord,
  PredictionExplanationResponse,
} from "../types/api";
import "./passport.css";
export function DecisionPassport({
  risks,
  h,
  onSelect,
}: {
  risks: RiskItemRecord[];
  h: number;
  onSelect: (f: string, m: string) => void;
}) {
  const [id, setId] = useState("");
  const r =
    risks.find((x) => `${x.facility_id}/${x.medicine_id}` === id) ?? risks[0];
  const [evidence, setEvidence] =
    useState<PredictionExplanationResponse | null>(null);
  const [status, setStatus] = useState("");
  const f = r?.facility_id,
    m = r?.medicine_id;
  useEffect(() => {
    const c = new AbortController();
    setEvidence(null);
    setStatus("Loading forecast evidence...");
    if (f && m)
      apiClient
        .getPredictionExplanation(f, m, h, c.signal)
        .then((x) => {
          if (!c.signal.aborted) {
            setEvidence(x);
            setStatus("");
          }
        })
        .catch(() => {
          if (!c.signal.aborted)
            setStatus(
              "Forecast explanation unavailable. Risk evidence remains visible.",
            );
        });
    return () => c.abort();
  }, [f, m, h]);
  if (!r) return null;
  const n = (v: number) =>
    v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const action =
    r.expected_unmet_demand > 0
      ? "Review redistribution feasibility and replenishment options."
      : "Monitor inventory and reassess at the next forecast.";
  const fields: [string, string][] = [
    ["Stockout probability", `${n(r.probability_of_stockout * 100)}%`],
    ["Available units", n(r.current_available_inventory)],
    ["Expected unmet units", n(r.expected_unmet_demand)],
    ["Expected demand", n(r.total_expected_demand)],
    ["Safety stock", n(r.recommended_safety_stock)],
    ["Reorder point", n(r.reorder_point_units)],
    ["Lead time", `${n(r.effective_lead_time_days)} days`],
    ["Estimated stockout date", r.estimated_stockout_date ?? "Not estimated"],
  ];
  const download = () => {
    const report = {
      type: "MEDNEXUS decision passport",
      generated_at: new Date().toISOString(),
      simulated: true,
      approval: "Human review required",
      horizon_days: h,
      risk: r,
      recommended_review: action,
      explanation: evidence,
      limitations:
        "Forecast estimates, not confirmed shortages. No transfer or order authorized.",
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = `passport-${r.facility_id}-${r.medicine_id}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="ix-panel dp-passport">
      <div className="dp-head">
        <div>
          <div className="ix-kicker">SENTINEL / DECISION PASSPORT</div>
          <h2>Evidence before action.</h2>
        </div>
        <ShieldCheck size={38} />
      </div>
      <label>
        INVESTIGATE PRIORITY CASE
        <select
          value={`${r.facility_id}/${r.medicine_id}`}
          onChange={(e) => setId(e.target.value)}
        >
          {risks.map((x) => (
            <option
              key={`${x.facility_id}/${x.medicine_id}`}
              value={`${x.facility_id}/${x.medicine_id}`}
            >
              #{x.rank} - {x.generic_name} / {x.facility_name}
            </option>
          ))}
        </select>
      </label>
      <div className="dp-case">
        <span>
          {r.risk_tier.toUpperCase()} / {r.criticality_level.toUpperCase()}
        </span>
        <h3>{r.generic_name}</h3>
        <p>
          {r.facility_name} / {h}-day horizon
        </p>
      </div>
      <div className="dp-grid">
        {fields.map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="dp-evidence">
        <h3>Recommended review</h3>
        <p>{action}</p>
        <h3>Predictive evidence</h3>
        {status && <p>{status}</p>}
        {evidence && (
          <>
            <ul>
              {evidence.predictive_associations.map((x, i) => (
                <li key={i}>{x}</li>
              ))}
            </ul>
            <p>{evidence.epistemic_note}</p>
          </>
        )}
        <p>
          Probability is a model estimate, not certainty. Proposed actions
          require human approval and operational feasibility checks.
        </p>
      </div>
      <div className="dp-actions">
        <button onClick={download}>
          <Download size={16} /> Export evidence JSON
        </button>
        <button onClick={() => onSelect(r.facility_id, r.medicine_id)}>
          Select forecast case <ArrowUpRight size={16} />
        </button>
      </div>
    </section>
  );
}
