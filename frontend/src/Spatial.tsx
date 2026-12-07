import { useState, useEffect, useRef, Suspense, lazy } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import { motion, AnimatePresence } from "motion/react";
import type { Group } from "three";
import { apiClient } from "./services/apiClient";
import type { AppRouteId } from "./components/EditorialPrimitives";
import type {
  FacilityRecord,
  MedicineRecord,
  MedicineForecastResponse,
  ExpiryBatchInfo,
  RiskItemRecord,
  ModelEvaluationResponse,
} from "./types/api";
import "./spatial.css";
export const sectors = [
  ["twin", "NEXUS", "The living city", "#83e0ba"],
  ["future", "ORACLE", "Prediction chamber", "#ff694d"],
  ["expiry", "CHRONOS", "Expiry vault", "#f6bd62"],
  ["redistribution", "FLUX", "Redistribution network", "#55dfdf"],
  ["procurement", "ORIGIN", "Supply foundry", "#759dff"],
  ["crisis", "PARADOX", "Parallel futures", "#ff526e"],
  ["decision", "SENTINEL", "Decision chamber", "#c5d1dc"],
  ["impact", "AXIOM", "Research observatory", "#c4a0ff"],
] as const;
type Sector = (typeof sectors)[number][0];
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
const Twin = lazy(() =>
  import("./pages/DigitalTwinPage").then((m) => ({
    default: m.DigitalTwinPage,
  })),
);
const Evidence = lazy(() =>
  import("./pages/IntelligencePage").then((m) => ({
    default: m.IntelligencePage,
  })),
);
function Sculpture({
  kind,
  color,
  values,
  day,
  onPick,
}: {
  kind: Sector | "hub";
  color: string;
  values: number[];
  day: number;
  onPick: (i: number) => void;
}) {
  const ref = useRef<Group>(null);
  useFrame((_, dt) => {
    if (
      ref.current &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      ref.current.rotation.y += dt * 0.09;
  });
  return (
    <group ref={ref}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.3, 0]}>
        <cylinderGeometry args={[4, 4, 0.12, 64]} />
        <meshStandardMaterial
          color="#151d26"
          metalness={0.65}
          roughness={0.4}
        />
      </mesh>
      {[2, 3, 4].map((r) => (
        <mesh key={r} rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.22, 0]}>
          <torusGeometry args={[r, 0.012, 6, 100]} />
          <meshBasicMaterial color={color} />
        </mesh>
      ))}
      {kind === "future" ? (
        <group rotation={[0, 0, -0.65]}>
          {[-1, 1].map((s, i) => (
            <mesh key={s} position={[0, s * (0.85 + day * 0.025), 0]}>
              <capsuleGeometry args={[0.8, 1.1, 12, 32]} />
              <meshStandardMaterial
                color={i ? color : "#c9d8de"}
                metalness={0.45}
                roughness={0.23}
                transparent={!i}
                opacity={i ? 1 : 0.55}
              />
            </mesh>
          ))}
          {Array.from({ length: 30 }, (_, i) => (
            <mesh
              key={i}
              position={[
                Math.sin(i * 2.4) * 0.55,
                ((i % 10) - 5) * 0.16,
                Math.cos(i * 2.4) * 0.55,
              ]}
            >
              <sphereGeometry args={[0.11, 10, 10]} />
              <meshStandardMaterial
                color={color}
                emissive={color}
                emissiveIntensity={0.3}
              />
            </mesh>
          ))}
        </group>
      ) : (
        values.slice(0, 36).map((v, i) => {
          const a = (i * 2 * Math.PI) / Math.max(1, values.length),
            r = kind === "hub" ? 2.8 : 1.3 + (i % 3) * 0.85;
          const height = 0.18 + Math.min(2.5, Math.max(0, v) * 2);
          return (
            <group
              key={i}
              position={[Math.cos(a) * r, -1.15, Math.sin(a) * r]}
              onClick={(e) => {
                e.stopPropagation();
                onPick(i);
              }}
            >
              <mesh position={[0, height / 2, 0]}>
                {kind === "expiry" ? (
                  <boxGeometry args={[0.55, height, 0.9]} />
                ) : kind === "hub" ? (
                  <octahedronGeometry args={[0.65, 0]} />
                ) : (
                  <boxGeometry args={[0.42, height, 0.42]} />
                )}
                <meshStandardMaterial
                  color={kind === "hub" ? (sectors[i]?.[3] ?? color) : color}
                  metalness={0.55}
                  roughness={0.25}
                  emissive={color}
                  emissiveIntensity={0.12}
                />
              </mesh>
              <mesh position={[0, height + 0.06, 0]}>
                <sphereGeometry args={[0.065, 8, 8]} />
                <meshBasicMaterial color="white" />
              </mesh>
            </group>
          );
        })
      )}
    </group>
  );
}
export function Spatial({
  route,
  facility,
  medicine,
  onSelect,
  onNavigate,
}: {
  route: AppRouteId | "hub";
  facility: string;
  medicine: string;
  onSelect: (f: string, m: string) => void;
  onNavigate: (r: AppRouteId | "hub") => void;
}) {
  const [fs, F] = useState<FacilityRecord[]>([]),
    [ms, M] = useState<MedicineRecord[]>([]),
    [forecast, Q] = useState<MedicineForecastResponse | null>(null),
    [expiry, E] = useState<ExpiryBatchInfo[]>([]),
    [risks, R] = useState<RiskItemRecord[]>([]),
    [evaluation, V] = useState<ModelEvaluationResponse | null>(null),
    [plan, P] = useState<Plan | null>(null),
    [error, X] = useState(""),
    [busy, B] = useState(false),
    [day, D] = useState(1),
    [shock, S] = useState(1.25),
    [playing, T] = useState(false),
    [picked, I] = useState(0),
    [evidence, H] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    Promise.all([
      apiClient.getFacilities(50, 0, c.signal),
      apiClient.getMedicines(100, 0, c.signal),
    ])
      .then(([f, m]) => {
        F(f.items);
        M(m.items);
      })
      .catch((e) => {
        if (!c.signal.aborted) X(String(e));
      });
    return () => c.abort();
  }, []);
  useEffect(() => {
    D(1);
    T(false);
    I(0);
    H(false);
    Q(null);
    E([]);
    R([]);
    V(null);
    P(null);
    X("");
    const c = new AbortController();
    B(true);
    async function load() {
      switch (route) {
        case "future":
          Q(
            await apiClient.getMedicineForecast(
              facility,
              medicine,
              14,
              c.signal,
            ),
          );
          break;
        case "expiry": {
          let offset = 0;
          const found: ExpiryBatchInfo[] = [];
          while (offset < 5000) {
            const x = await apiClient.getExpiryBatches(
              { days_horizon: 30, include_expired: false, limit: 150, offset },
              c.signal,
            );
            found.push(...x.items.filter((b) => b.medicine_id === medicine));
            offset += x.items.length;
            if (!x.items.length || offset >= x.total) break;
          }
          if (!c.signal.aborted) E(found);
          break;
        }
        case "redistribution":
        case "procurement":
        case "crisis": {
          const r = await fetch(
            `/api/v1/intelligence/medicine/${medicine}?horizon_days=14`,
            { signal: c.signal },
          );
          if (!r.ok) throw Error(`HTTP ${r.status}`);
          P(await r.json());
          break;
        }
        case "decision":
          R(
            (
              await apiClient.getNetworkRisk(
                { horizon_days: 14, limit: 100 },
                c.signal,
              )
            ).items,
          );
          break;
        case "impact":
          V(await apiClient.getModelEvaluation(c.signal));
          break;
      }
    }
    load()
      .catch((e) => {
        if (!c.signal.aborted) X(String(e));
      })
      .finally(() => {
        if (!c.signal.aborted) B(false);
      });
    return () => c.abort();
  }, [route, facility, medicine]);
  useEffect(() => {
    if (!playing) return;
    const t = window.setInterval(() => D((d) => Math.min(14, d + 1)), 750);
    return () => clearInterval(t);
  }, [playing]);
  useEffect(() => {
    if (day === 14) T(false);
  }, [day]);
  const meta = sectors.find((s) => s[0] === route),
    color = meta?.[3] ?? "#83e0ba";
  const point = forecast?.daily_trajectory[day - 1];
  const due = expiry.filter((b) => b.days_to_expiry <= day);
  const selectedRisks = risks.filter((r) => r.medicine_id === medicine);
  const models = Object.entries(evaluation?.test_report.models ?? {});
  const flows =
    route === "redistribution"
      ? plan?.transfers.map((t) => ({
          name: t.source_facility_id + " > " + t.destination_facility_id,
          q: t.quantity,
          d: t.arrival_day,
        }))
      : plan?.procurement.map((p) => ({
          name: p.facility_id,
          q: p.recommended_order_units,
          d: p.lead_time_days,
        }));
  const outcomes =
    plan && route === "crisis"
      ? [0, 1, 2].map((mode) => {
          let unmet = 0;
          const stock = new Map(
            plan.facilities.map((f) => [f.facility_id, f.available_units]),
          );
          for (let d = 1; d <= day; d++) {
            if (mode > 0)
              for (const p of plan.procurement)
                if (Math.max(1, Math.ceil(p.lead_time_days)) === d)
                  stock.set(
                    p.facility_id,
                    (stock.get(p.facility_id) ?? 0) + p.recommended_order_units,
                  );
            if (mode === 2)
              for (const t of plan.transfers)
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
            for (const f of plan.facilities) {
              const need = (f.expected_demand / 14) * shock,
                s = stock.get(f.facility_id) ?? 0;
              unmet += Math.max(0, need - s);
              stock.set(f.facility_id, Math.max(0, s - need));
            }
          }
          return unmet;
        })
      : [];
  const values =
    route === "hub"
      ? Array(8).fill(0.6)
      : route === "expiry"
        ? expiry.slice(0, 36).map((b) => (b.days_to_expiry <= day ? 1 : 0.15))
        : route === "decision"
          ? selectedRisks.map((r) => r.probability_of_stockout)
          : route === "impact"
            ? models.map(([, m]) => m.overall.wape)
            : route === "crisis"
              ? outcomes.map((v) => v / Math.max(1, ...outcomes))
              : (flows?.slice(0, 36).map((f) => (day >= f.d ? 1 : 0.15)) ?? []);
  return (
    <div
      className="sp-world"
      style={{ "--signal": color } as React.CSSProperties}
    >
      <div className="sp-top">
        <button onClick={() => onNavigate("landing")}>MEDNEXUS / EXIT</button>
        <button onClick={() => onNavigate("hub")}>SECTOR MAP</button>
        <span>SIMULATED RESEARCH NETWORK</span>
      </div>
      <div className="sp-select">
        <select
          aria-label="Medicine"
          value={medicine}
          onChange={(e) => onSelect(facility, e.target.value)}
        >
          {!ms.some((m) => m.medicine_id === medicine) && (
            <option>{medicine}</option>
          )}
          {ms.map((m) => (
            <option key={m.medicine_id} value={m.medicine_id}>
              {m.generic_name} / {m.strength}
            </option>
          ))}
        </select>
        <select
          aria-label="Facility"
          value={facility}
          onChange={(e) => onSelect(e.target.value, medicine)}
        >
          {!fs.some((f) => f.facility_id === facility) && (
            <option>{facility}</option>
          )}
          {fs.map((f) => (
            <option key={f.facility_id} value={f.facility_id}>
              {f.name}
            </option>
          ))}
        </select>
      </div>
      <AnimatePresence mode="wait">
        <motion.section
          key={route}
          className="sp-scene"
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.45 }}
        >
          <div className="sp-title">
            <small>
              THE ANATOMY OF TOMORROW /{" "}
              {route === "hub"
                ? "00"
                : String(sectors.findIndex((s) => s[0] === route) + 1).padStart(
                    2,
                    "0",
                  )}
            </small>
            <h1>{meta?.[1] ?? "MEDNEXUS"}</h1>
            <p>{meta?.[2] ?? "Eight connected intelligence environments"}</p>
          </div>
          {route === "twin" ? (
            <div className="sp-twin">
              <Suspense fallback={<p>Loading city...</p>}>
                <Twin
                  onNavigate={onNavigate}
                  onInspectForecast={(f, m) => {
                    onSelect(f, m);
                    onNavigate("future");
                  }}
                />
              </Suspense>
            </div>
          ) : (
            <>
              <div className="sp-canvas">
                <Canvas
                  dpr={[1, 1.25]}
                  camera={{ position: [6, 5, 8], fov: 44 }}
                >
                  <ambientLight intensity={1.4} />
                  <directionalLight position={[3, 7, 5]} intensity={3} />
                  <pointLight
                    position={[-4, 2, -3]}
                    color={color}
                    intensity={30}
                  />
                  <Sculpture
                    kind={route as Sector | "hub"}
                    color={color}
                    values={values}
                    day={day}
                    onPick={(i) => {
                      I(i);
                      if (route === "hub" && sectors[i])
                        onNavigate(sectors[i][0]);
                    }}
                  />
                  <OrbitControls
                    enablePan={false}
                    minDistance={5}
                    maxDistance={16}
                  />
                </Canvas>
              </div>
              <aside className="sp-readout">
                {busy ? (
                  <p>Computing intelligence...</p>
                ) : error ? (
                  <p role="alert">{error}</p>
                ) : route === "hub" ? (
                  <p>
                    Choose a sector below or select a crystal. Drag to orbit.
                  </p>
                ) : route === "future" ? (
                  <>
                    <strong>
                      {forecast
                        ? (forecast.probability_of_stockout * 100).toFixed(1) +
                          "%"
                        : "--"}
                    </strong>
                    <p>14-day stockout probability</p>
                    <h2>
                      {point?.projected_available_inventory_p50.toFixed(1) ??
                        "--"}{" "}
                      units
                    </h2>
                    <p>Median inventory on {point?.forecast_date ?? "--"}</p>
                  </>
                ) : route === "expiry" ? (
                  <>
                    <strong>{due.length}</strong>
                    <p>Loaded matching batches due by day {day}</p>
                    <p>
                      {expiry[picked]?.batch_code ?? "Select a batch object"} /{" "}
                      {expiry[picked]?.expiry_date ?? ""}
                    </p>
                    <small>Scans up to 5,000 expiry records.</small>
                  </>
                ) : route === "crisis" ? (
                  <>
                    {outcomes.map((v, i) => (
                      <p key={i}>
                        {
                          [
                            "No receipts",
                            "Procurement",
                            "Procurement + transfers",
                          ][i]
                        }{" "}
                        <b>{v.toFixed(1)}</b> unmet units
                      </p>
                    ))}
                    <label>
                      Demand shock {shock.toFixed(2)}x
                      <input
                        type="range"
                        min="1"
                        max="2.5"
                        step=".05"
                        value={shock}
                        onChange={(e) => S(+e.target.value)}
                      />
                    </label>
                    <small>
                      Illustrative replay: flat demand, fixed arrivals, no batch
                      expiry or reoptimization.
                    </small>
                  </>
                ) : route === "decision" ? (
                  <>
                    <strong>{selectedRisks.length}</strong>
                    <p>Matching cases in top 100 network risks</p>
                    {selectedRisks[picked] && (
                      <button
                        onClick={() => {
                          onSelect(selectedRisks[picked].facility_id, medicine);
                          onNavigate("future");
                        }}
                      >
                        Investigate {selectedRisks[picked].facility_name}
                      </button>
                    )}
                  </>
                ) : route === "impact" ? (
                  <>
                    {models.map(([n, m]) => (
                      <p key={n}>
                        {n} <b>{(m.overall.wape * 100).toFixed(1)}%</b>
                      </p>
                    ))}
                    <small>Held-out WAPE; lower is better.</small>
                  </>
                ) : (
                  <>
                    <strong>{flows?.length ?? 0}</strong>
                    <p>Proposed movements / orders</p>
                    {flows?.[picked] && (
                      <p>
                        {flows[picked].name}: {flows[picked].q} units / arrival
                        day {flows[picked].d}
                      </p>
                    )}
                    <small>
                      Objects illuminate at proposed arrival. No executed
                      shipments.
                    </small>
                  </>
                )}
              </aside>
            </>
          )}
          {[
            "future",
            "expiry",
            "redistribution",
            "procurement",
            "crisis",
          ].includes(route) && (
            <div className="sp-time">
              <button
                onClick={() => {
                  if (day === 14) D(1);
                  T(!playing);
                }}
              >
                {playing ? "PAUSE" : "PLAY"}
              </button>
              <label>
                SIMULATED DAY {day}
                <input
                  type="range"
                  min="1"
                  max="14"
                  value={day}
                  onChange={(e) => D(+e.target.value)}
                />
              </label>
            </div>
          )}
        </motion.section>
      </AnimatePresence>
      <nav className="sp-dock">
        {sectors.map((s, i) => (
          <button
            key={s[0]}
            className={route === s[0] ? "selected" : ""}
            style={{ "--local": s[3] } as React.CSSProperties}
            onClick={() => onNavigate(s[0])}
          >
            <i />
            <small>0{i + 1}</small>
            <b>{s[1]}</b>
          </button>
        ))}
      </nav>
      {route !== "hub" && route !== "twin" && (
        <>
          <button className="sp-evidence" onClick={() => H(!evidence)}>
            {evidence ? "CLOSE" : "OPEN"} SCIENTIFIC EVIDENCE
          </button>
          {evidence && (
            <div className="sp-paper">
              <Suspense fallback={<p>Loading evidence...</p>}>
                <Evidence
                  route={route}
                  facility={facility}
                  medicine={medicine}
                  onSelect={onSelect}
                />
              </Suspense>
            </div>
          )}
        </>
      )}
    </div>
  );
}
