import { useState, useMemo, useEffect } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import { motion } from "motion/react";
import { apiClient } from "../services/apiClient";
import type {
  MedicineForecastResponse,
  ExpiryBatchInfo,
  RiskItemRecord,
  ModelEvaluationResponse,
} from "../types/api";
import "./living.css";
type Plan = {
  facilities: {
    facility_id: string;
    available_units: number;
    expected_demand: number;
  }[];
  transfers: {
    source_facility_id: string;
    destination_facility_id: string;
    quantity: number;
    arrival_day: number;
  }[];
  procurement: {
    facility_id: string;
    recommended_order_units: number;
    lead_time_days: number;
  }[];
};
const colors: Record<string, string> = {
  future: "#ed5038",
  expiry: "#d9a346",
  redistribution: "#71c6a1",
  procurement: "#83aaff",
  crisis: "#ff615b",
  decision: "#e7b85c",
  impact: "#bba9f3",
};
function Capsule({ split, color }: { split: number; color: string }) {
  return (
    <group rotation={[0, 0, -0.55]}>
      <mesh position={[0, 0.55 + split, 0]}>
        <capsuleGeometry args={[0.62, 0.85, 12, 32]} />
        <meshStandardMaterial color={color} metalness={0.25} roughness={0.24} />
      </mesh>
      <mesh position={[0, -0.65 - split, 0]}>
        <capsuleGeometry args={[0.62, 0.85, 12, 32]} />
        <meshStandardMaterial
          color="#eee8d9"
          transparent
          opacity={0.65}
          roughness={0.2}
        />
      </mesh>
      {Array.from({ length: 18 }, (_, i) => (
        <mesh
          key={i}
          position={[
            Math.sin(i * 2.4) * 0.38,
            ((i % 6) - 2.5) * 0.19,
            Math.cos(i * 2.4) * 0.38,
          ]}
        >
          <sphereGeometry args={[0.09, 12, 12]} />
          <meshStandardMaterial color={color} />
        </mesh>
      ))}
    </group>
  );
}
function Scene({
  kind,
  split,
  color,
}: {
  kind: string;
  split: number;
  color: string;
}) {
  return (
    <Canvas
      dpr={[1, 1.4]}
      frameloop="demand"
      camera={{ position: [4, 3, 6], fov: 42 }}
    >
      <ambientLight intensity={1.5} />
      <directionalLight position={[3, 5, 4]} intensity={3} />
      <directionalLight position={[-3, 1, -2]} intensity={1.2} color={color} />
      {kind === "future" ? (
        <Capsule split={split} color={color} />
      ) : (
        <group rotation={[-0.25, 0.3, 0]}>
          {Array.from({ length: 12 }, (_, i) => (
            <mesh
              key={i}
              position={[
                ((i % 4) - 1.5) * 0.85,
                (Math.floor(i / 4) - 1) * 0.85,
                0,
              ]}
            >
              <capsuleGeometry args={[0.24, 0.22, 8, 20]} />
              <meshStandardMaterial
                color={i < split ? color : "#dedbd1"}
                metalness={0.3}
                roughness={0.3}
              />
            </mesh>
          ))}
          <mesh position={[0, 0, -0.32]}>
            <boxGeometry args={[3.5, 2.7, 0.22]} />
            <meshStandardMaterial
              color="#a5a8aa"
              metalness={0.7}
              roughness={0.3}
            />
          </mesh>
        </group>
      )}
      <OrbitControls enablePan={false} minDistance={3} maxDistance={10} />
    </Canvas>
  );
}
export function LivingSector({
  route,
  forecast,
  expiry,
  plan,
  risks,
  evaluation,
  medicine,
  h,
}: {
  route: string;
  forecast: MedicineForecastResponse | null;
  expiry: ExpiryBatchInfo[];
  plan: Plan | null;
  risks: RiskItemRecord[];
  evaluation: ModelEvaluationResponse | null;
  medicine: string;
  h: number;
}) {
  const [day, setDay] = useState(1),
    [split, setSplit] = useState(0.35),
    [shock, setShock] = useState(1.25),
    [scenarioPlan, setScenarioPlan] = useState<Plan | null>(null),
    [err, setErr] = useState(""),
    [running, setRunning] = useState(false);
  useEffect(() => {
    setDay(1);
    setRunning(false);
    setScenarioPlan(null);
    setErr("");
  }, [route, medicine, h]);
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(
      () => setDay((d) => Math.min(h, d + 1)),
      650,
    );
    return () => clearInterval(timer);
  }, [running, h]);
  useEffect(() => {
    if (day >= h) setRunning(false);
  }, [day, h]);
  const color = colors[route] ?? "#ed5038";
  const due = expiry.filter((b) => b.days_to_expiry <= day);
  const point =
    forecast?.daily_trajectory[
      Math.min(day, forecast.daily_trajectory.length) - 1
    ];
  const compare = useMemo(() => {
    if (!scenarioPlan) return null;
    return [0, 1, 2].map((mode) => {
      let unmet = 0;
      const stock = new Map(
        scenarioPlan.facilities.map((f) => [f.facility_id, f.available_units]),
      );
      for (let d = 1; d <= day; d++) {
        if (mode > 0)
          for (const p of scenarioPlan.procurement)
            if (Math.max(1, Math.ceil(p.lead_time_days)) === d)
              stock.set(
                p.facility_id,
                (stock.get(p.facility_id) ?? 0) + p.recommended_order_units,
              );
        if (mode === 2)
          for (const t of scenarioPlan.transfers)
            if (Math.max(1, t.arrival_day) === d) {
              const q = Math.min(
                stock.get(t.source_facility_id) ?? 0,
                t.quantity,
              );
              stock.set(
                t.source_facility_id,
                (stock.get(t.source_facility_id) ?? 0) - q,
              );
              stock.set(
                t.destination_facility_id,
                (stock.get(t.destination_facility_id) ?? 0) + q,
              );
            }
        for (const f of scenarioPlan.facilities) {
          const demand = (f.expected_demand / h) * shock;
          const s = stock.get(f.facility_id) ?? 0;
          unmet += Math.max(0, demand - s);
          stock.set(f.facility_id, Math.max(0, s - demand));
        }
      }
      return unmet;
    });
  }, [scenarioPlan, day, h, shock]);
  async function run() {
    setErr("");
    try {
      const r = await fetch(
        `/api/v1/intelligence/medicine/${encodeURIComponent(medicine)}?horizon_days=${h}`,
      );
      if (!r.ok) throw Error(`HTTP ${r.status}`);
      setScenarioPlan(await r.json());
      setDay(1);
      setRunning(true);
    } catch (e) {
      setErr(String(e));
    }
  }
  return (
    <section
      className={"living living-" + route}
      style={{ "--signal": color } as React.CSSProperties}
    >
      <div className="living-copy">
        <small>MEDNEXUS / LIVING SECTOR / {route.toUpperCase()}</small>
        <h2>
          {
            {
              future: "Anatomy of supply.",
              expiry: "Time is inventory.",
              redistribution: "Every movement matters.",
              procurement: "The supply pipeline.",
              crisis: "Three possible futures.",
              decision: "The risk field.",
              impact: "Intelligence under test.",
            }[route]
          }
        </h2>
        <p>
          {route === "future"
            ? "Rotate the conceptual medicine model and inspect the forecast timeline."
            : route === "expiry"
              ? "Advance simulated time to inspect batches approaching expiry."
              : route === "crisis"
                ? "Explore a deterministic demand shock against existing proposals."
                : "Explore computed evidence through a visual instrument."}
        </p>
        {[
          "future",
          "expiry",
          "crisis",
          "redistribution",
          "procurement",
        ].includes(route) && (
          <>
            <label>
              SIMULATED DAY {day} / {h}
              <input
                type="range"
                min={1}
                max={h}
                value={day}
                onChange={(e) => setDay(+e.target.value)}
              />
            </label>
            <button
              onClick={() => {
                if (day === h) setDay(1);
                setRunning(!running);
              }}
            >
              {running ? "Pause" : "Play timeline"}
            </button>
          </>
        )}
        {route === "future" && (
          <label>
            EXPLODED VIEW
            <input
              type="range"
              min={0}
              max={1.3}
              step={0.05}
              value={split}
              onChange={(e) => setSplit(+e.target.value)}
            />
          </label>
        )}
        {route === "crisis" && (
          <>
            <label>
              DEMAND MULTIPLIER {shock.toFixed(2)}x
              <input
                type="range"
                min={1}
                max={2.5}
                step={0.05}
                value={shock}
                onChange={(e) => setShock(+e.target.value)}
              />
            </label>
            <button onClick={run}>Compute comparison for {medicine}</button>
            {err && <p role="alert">{err}</p>}
          </>
        )}
      </div>
      <div className="living-stage">
        {route === "future" && (
          <>
            <Scene kind="future" split={split} color={color} />
            <div className="living-readout">
              {point
                ? `${point.projected_available_inventory_p50.toFixed(1)} units / median projected stock`
                : "Awaiting forecast"}
            </div>
          </>
        )}
        {route === "expiry" && (
          <>
            <Scene
              kind="expiry"
              split={Math.min(12, due.length)}
              color={color}
            />
            <div className="living-readout">
              {due.length} of {expiry.length} loaded batches due by day {day} /
              illustrative pack
            </div>
          </>
        )}
        {route === "redistribution" && (
          <div className="living-flow">
            {plan?.transfers.length ? (
              plan.transfers.slice(0, 8).map((t, i) => (
                <div key={i}>
                  <span>{t.source_facility_id}</span>
                  <div className="living-track">
                    <motion.i
                      animate={{ left: day >= t.arrival_day ? "95%" : "0%" }}
                      transition={{ duration: 0.7 }}
                    />
                  </div>
                  <span>{t.destination_facility_id}</span>
                  <small>
                    {t.quantity} proposed units / arrival day {t.arrival_day}
                  </small>
                </div>
              ))
            ) : (
              <p>
                No feasible transfer proposals loaded. No movement is invented.
              </p>
            )}
          </div>
        )}
        {route === "procurement" && (
          <div className="living-flow">
            {plan?.procurement.slice(0, 8).map((p, i) => (
              <div key={i}>
                <span>{p.facility_id}</span>
                <div className="living-track">
                  <motion.i
                    animate={{
                      left: `${Math.min(95, (day / Math.max(1, p.lead_time_days)) * 95)}%`,
                    }}
                  />
                </div>
                <span>{p.recommended_order_units} units</span>
                <small>Proposed arrival day {p.lead_time_days}</small>
              </div>
            ))}
          </div>
        )}
        {route === "crisis" && (
          <div className="living-compare">
            {compare ? (
              compare.map((v, i) => (
                <div key={i}>
                  <small>
                    {
                      [
                        "No receipts",
                        "Procurement only",
                        "Procurement + transfers",
                      ][i]
                    }
                  </small>
                  <motion.strong
                    key={v}
                    initial={{ opacity: 0.3, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                  >
                    {v.toFixed(1)}
                  </motion.strong>
                  <span>cumulative unmet units</span>
                </div>
              ))
            ) : (
              <p>Run comparison to calculate outcomes.</p>
            )}
            <p>
              Illustrative deterministic replay: flat daily demand, no batch
              expiry, fixed lead times, no new optimization under shock.
              Existing proposals only; not a validated counterfactual engine.
            </p>
          </div>
        )}
        {route === "decision" && (
          <div className="living-radar">
            {risks.slice(0, 12).map((r, i) => (
              <div key={i}>
                <span>{r.generic_name}</span>
                <motion.i
                  initial={{ width: 0 }}
                  animate={{ width: `${r.probability_of_stockout * 100}%` }}
                />
                <b>{(r.probability_of_stockout * 100).toFixed(0)}%</b>
              </div>
            ))}
          </div>
        )}
        {route === "impact" && (
          <div className="living-radar">
            {Object.entries(evaluation?.test_report.models ?? {}).map(
              ([n, v]) => (
                <div key={n}>
                  <span>{n}</span>
                  <motion.i
                    initial={{ width: 0 }}
                    animate={{
                      width: `${Math.min(100, v.overall.wape * 100)}%`,
                    }}
                  />
                  <b>{(v.overall.wape * 100).toFixed(1)}%</b>
                </div>
              ),
            )}
            <small>Held-out WAPE / lower is better</small>
          </div>
        )}
      </div>
    </section>
  );
}
export function JudgeGuide({
  onNavigate,
  onCase,
  onClose,
}: {
  onNavigate: (
    r:
      | "twin"
      | "future"
      | "expiry"
      | "redistribution"
      | "procurement"
      | "crisis"
      | "decision"
      | "impact",
  ) => void;
  onCase: (f: string, m: string) => void;
  onClose: () => void;
}) {
  const steps = [
    "twin",
    "future",
    "expiry",
    "redistribution",
    "procurement",
    "crisis",
    "impact",
  ] as const;
  const [i, setI] = useState(0);
  const [note, setNote] = useState("Loading ranked case...");
  useEffect(() => {
    const c = new AbortController();
    apiClient
      .getNetworkRisk({ horizon_days: 14, limit: 1 }, c.signal)
      .then((r) => {
        const x = r.items[0];
        if (x) {
          onCase(x.facility_id, x.medicine_id);
          setNote(x.generic_name + " / " + x.facility_name);
        } else setNote("No ranked case available");
      })
      .catch(() => setNote("Risk lookup unavailable"));
    return () => c.abort();
  }, [onCase]);
  return (
    <div className="living-guide">
      <small>
        JUDGE EXPERIENCE / {i + 1} OF {steps.length}
      </small>
      <strong>{steps[i].toUpperCase()}</strong>
      <span>{note}</span>
      <button
        disabled={i === 0}
        onClick={() => {
          setI(i - 1);
          onNavigate(steps[i - 1]);
        }}
      >
        Previous
      </button>
      <button
        onClick={() => {
          if (i === steps.length - 1) {
            onClose();
            return;
          }
          setI(i + 1);
          onNavigate(steps[i + 1]);
        }}
      >
        {i === steps.length - 1 ? "Finish" : "Next sector"}
      </button>
      <button onClick={onClose}>Exit</button>
    </div>
  );
}
