import { useState, useEffect } from "react";
import {
  Building2,
  Activity,
  Clock3,
  Truck,
  Package,
  FlaskConical,
  Radar,
  Microscope,
  ArrowDownRight,
} from "lucide-react";
import type { FacilityRecord } from "../types/api";
import { apiClient } from "../services/apiClient";
import "./RealStudies.css";
const studies = {
  twin: {
    n: "01",
    name: "NEXUS",
    title: "The architecture of care",
    desc: "Explore the facilities that form our simulated healthcare network.",
    icon: Building2,
    terms: ["Facilities", "Inventory", "Connectivity"],
    color: "#285548",
  },
  future: {
    n: "02",
    name: "ORACLE",
    title: "Tomorrow, in focus",
    desc: "Investigate predicted demand, uncertainty and emerging stockout risks.",
    icon: Activity,
    terms: ["Demand", "Forecast", "Uncertainty"],
    color: "#a44730",
  },
  expiry: {
    n: "03",
    name: "CHRONOS",
    title: "The cost of time",
    desc: "Explore the shelf life of medicine before valuable stock becomes waste.",
    icon: Clock3,
    terms: ["Batch", "Shelf life", "Exposure"],
    color: "#92703b",
  },
  redistribution: {
    n: "04",
    name: "FLUX",
    title: "Supply in motion",
    desc: "Examine proposed transfers between facilities with surplus and need.",
    icon: Truck,
    terms: ["Surplus", "Routes", "Allocation"],
    color: "#285548",
  },
  procurement: {
    n: "05",
    name: "ORIGIN",
    title: "Before the shortage",
    desc: "Review replenishment proposals and supplier lead times.",
    icon: Package,
    terms: ["Supplier", "Lead time", "Orders"],
    color: "#365b75",
  },
  crisis: {
    n: "06",
    name: "PARADOX",
    title: "Possible futures",
    desc: "Explore simulated disruptions and compare intervention strategies.",
    icon: FlaskConical,
    terms: ["Scenario", "Disruption", "Response"],
    color: "#a44730",
  },
  decision: {
    n: "07",
    name: "SENTINEL",
    title: "Signals in the noise",
    desc: "Investigate risk factors and the evidence behind model predictions.",
    icon: Radar,
    terms: ["Risk", "Evidence", "Review"],
    color: "#285548",
  },
  impact: {
    n: "08",
    name: "AXIOM",
    title: "Proof, not promises",
    desc: "Inspect model evaluation and the limitations of the simulation.",
    icon: Microscope,
    terms: ["Validation", "Error", "Evidence"],
    color: "#665477",
  },
};
export function RealStudies({
  route,
  facility,
  medicine,
  facilities,
  onFacility,
}: {
  route: string;
  facility: string;
  medicine: string;
  facilities: FacilityRecord[];
  onFacility: (id: string) => void;
}) {
  const s = studies[route as keyof typeof studies] ?? studies.twin;
  const [day, D] = useState(0),
    [units, U] = useState<number | null>(null),
    [error, E] = useState("");
  useEffect(() => {
    if (route !== "expiry") return;
    const c = new AbortController();
    U(null);
    E("");
    apiClient
      .getExpiryBatches(
        { facility_id: facility, days_horizon: 90, limit: 100 },
        c.signal,
      )
      .then((v) =>
        U(
          v.items
            .filter(
              (x) =>
                x.medicine_id === medicine &&
                x.days_to_expiry >= 0 &&
                x.days_to_expiry <= day,
            )
            .reduce((a, b) => a + b.available_qty, 0),
        ),
      )
      .catch((e) => {
        if (!c.signal.aborted) E(String(e));
      });
    return () => c.abort();
  }, [route, facility, medicine, day]);
  return (
    <section
      className="rs-panel"
      style={{ "--rs-ink": s.color } as React.CSSProperties}
    >
      <div className="rs-art" aria-hidden="true">
        <div className="rs-art-top">
          <span>MEDNEXUS / RESEARCH ATLAS</span>
          <span>PLATE {s.n}</span>
        </div>
        <div className="rs-watermark">{s.n}</div>
        <div className="rs-orbit rs-orbit-a" />
        <div className="rs-orbit rs-orbit-b" />
        <div className="rs-orbit rs-orbit-c" />
        <img
          className="rs-custom-art"
          src={`/sector-art-v2/${route in studies ? route : "twin"}.webp`}
          alt=""
          decoding="async"
        />
        <div className="rs-terms">
          {s.terms.map((t, i) => (
            <span key={t}>
              <b>0{i + 1}</b>
              {t}
            </span>
          ))}
        </div>
        <div className="rs-art-bottom">{s.name} / CONCEPTUAL STUDY</div>
      </div>
      <div className="rs-copy">
        <div className="rs-kicker">
          SECTOR {s.n} / {s.name}
        </div>
        <h2>{s.title}</h2>
        <p>{s.desc}</p>
        {route === "twin" && (
          <label>
            Inspect a simulated facility
            <select
              value={facility}
              onChange={(e) => onFacility(e.target.value)}
            >
              {facilities.map((f) => (
                <option key={f.facility_id} value={f.facility_id}>
                  {f.name}
                </option>
              ))}
            </select>
          </label>
        )}
        {route === "expiry" && (
          <label>
            Advance simulated time: {day} days
            <input
              type="range"
              min="0"
              max="90"
              value={day}
              onChange={(e) => D(+e.target.value)}
            />
            <span>
              {error ||
                (units === null
                  ? "Loading batch data..."
                  : `${units} units reaching expiry in returned batches, before consumption.`)}
            </span>
          </label>
        )}
        <div className="rs-note">
          <ArrowDownRight size={20} /> Analytical workspace below
        </div>
      </div>
    </section>
  );
}
