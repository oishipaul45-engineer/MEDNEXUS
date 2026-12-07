import "./accessibility.css";
import AuthGate from "./components/AuthGate";
import "./care-grid.css";
import Cortex from "./components/Cortex";
import { useState, useEffect, lazy, Suspense } from "react";
import { motion, AnimatePresence, MotionConfig } from "motion/react";
const CapsuleOrbit = lazy(() =>
  import("./components/CapsuleOrbit").then((m) => ({
    default: m.CapsuleOrbit,
  })),
);
import { RealStudies } from "./components/RealStudies";
import { apiClient } from "./services/apiClient";
import type { AppRouteId } from "./components/EditorialPrimitives";
import type { FacilityRecord, MedicineRecord } from "./types/api";
import "./index.css";
import "./museum.css";
import {
  Menu,
  X,
  LayoutDashboard,
  Building2,
  Activity,
  Clock3,
  Truck,
  Package,
  FlaskConical,
  Radar,
  Microscope,
  ArrowUpRight,
} from "lucide-react";
import "./experience.css";
import "./editorial-new.css";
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
const sectors = [
  [
    "twin",
    "NEXUS",
    "An atlas of care",
    "Every facility is a point of consequence.",
    "#244b40",
  ],
  [
    "future",
    "ORACLE",
    "Tomorrow, dissected",
    "See the shortage before it happens.",
    "#e74925",
  ],
  [
    "expiry",
    "CHRONOS",
    "Time is a material",
    "Every batch has a finite future.",
    "#b77b28",
  ],
  [
    "redistribution",
    "FLUX",
    "Nothing stands still",
    "Move medicine where it matters.",
    "#244b40",
  ],
  [
    "procurement",
    "ORIGIN",
    "The supply apparatus",
    "Anticipate the next replenishment.",
    "#3456a4",
  ],
  [
    "crisis",
    "PARADOX",
    "The other tomorrow",
    "Compare possible intervention strategies.",
    "#e74925",
  ],
  [
    "decision",
    "SENTINEL",
    "Signals in the noise",
    "Investigate the evidence behind risk.",
    "#424540",
  ],
  [
    "impact",
    "AXIOM",
    "Proof, not promises",
    "Inspect the science behind the system.",
    "#65578d",
  ],
] as const;
type Sector = (typeof sectors)[number][0];
function MednexusWorkspace() {
  const [drawer, setDrawer] = useState(false);
  const [route, R] = useState<Sector | "landing">("landing"),
    [facility, F] = useState("FAC-HSP-01"),
    [medicine, M] = useState("MED-001"),
    [fs, SF] = useState<FacilityRecord[]>([]),
    [ms, SM] = useState<MedicineRecord[]>([]),
    [error, E] = useState("");
  useEffect(() => {
    const c = new AbortController();
    Promise.all([
      apiClient.getFacilities(50, 0, c.signal),
      apiClient.getMedicines(100, 0, c.signal),
    ])
      .then(([f, m]) => {
        SF(f.items);
        SM(m.items);
      })
      .catch((e) => {
        if (!c.signal.aborted) E(String(e));
      });
    return () => c.abort();
  }, []);
  useEffect(() => {
    if (!drawer) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setDrawer(false);
        document.querySelector<HTMLButtonElement>(".ed-brand")?.focus();
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [drawer]);
  function go(r: AppRouteId) {
    setDrawer(false);
    R(r === "landing" ? "landing" : r);
    window.scrollTo(0, 0);
  }
  const s = sectors.find((x) => x[0] === route);
  return (
    <div
      className="ed-root"
      style={{ "--ed-accent": s?.[4] ?? "#e74925" } as React.CSSProperties}
    >
      <a className="mn-skip-link" href="#mn-main">
        Skip to main content
      </a>
      <header className="ed-header">
        <button
          onClick={() => setDrawer((v) => !v)}
          aria-expanded={drawer}
          aria-label="Toggle navigation"
          aria-controls="mn-navigation"
          className="ed-brand"
        >
          <Menu size={22} />
          <img
            src="/mednexus-header.webp"
            alt="MEDNEXUS"
            style={{
              width: 280,
              maxWidth: "65vw",
              height: 60,
              objectFit: "contain",
              display: "block",
            }}
          />
        </button>
        <span>INDEPENDENT RESEARCH SYSTEM / 001</span>
        <button onClick={() => go("twin")}>ENTER THE ATLAS &gt;</button>
      </header>
      <AnimatePresence>
        {drawer && (
          <>
            <motion.button
              className="museum-scrim"
              aria-label="Close navigation"
              onClick={() => setDrawer(false)}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            />
            <motion.aside
              id="mn-navigation"
              role="navigation"
              className="museum-drawer"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", damping: 30, stiffness: 260 }}
              aria-label="Intelligence navigation"
            >
              <div className="museum-brand">
                MEDNEXUS
                <button
                  aria-label="Close navigation"
                  onClick={() => setDrawer(false)}
                >
                  <X />
                </button>
              </div>
              <small>INTELLIGENCE DASHBOARD / 01</small>
              <div className="museum-links">
                <button
                  className={route === "landing" ? "active" : ""}
                  onClick={() => go("landing")}
                >
                  <LayoutDashboard /> Overview
                </button>
                {sectors.map((x, i) => {
                  const Icon = [
                    Building2,
                    Activity,
                    Clock3,
                    Truck,
                    Package,
                    FlaskConical,
                    Radar,
                    Microscope,
                  ][i];
                  return (
                    <button
                      key={x[0]}
                      className={route === x[0] ? "active" : ""}
                      onClick={() => go(x[0])}
                    >
                      <Icon />
                      <span>
                        {
                          [
                            "Facilities",
                            "Forecast",
                            "Expiry watch",
                            "Redistribution",
                            "Procurement",
                            "Intervention lab",
                            "Risk investigation",
                            "Model evaluation",
                          ][i]
                        }
                        <small>{x[1]}</small>
                      </span>
                      <ArrowUpRight className="museum-arrow" />
                    </button>
                  );
                })}
              </div>
              <div className="museum-status">
                <small>SIMULATED NETWORK</small>
                <div>
                  <span>
                    Facilities<strong>{fs.length || "--"}</strong>
                  </span>
                  <span>
                    Medicines<strong>{ms.length || "--"}</strong>
                  </span>
                </div>
                <p>
                  {error
                    ? "Data connection unavailable"
                    : fs.length && ms.length
                      ? "Network data loaded"
                      : "Connecting to intelligence engine..."}
                </p>
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>
      <AnimatePresence mode="wait">
        <motion.main
          id="mn-main"
          tabIndex={-1}
          key={route}
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.35 }}
        >
          {route === "landing" ? (
            <>
              <section className="ed-hero">
                <div className="ed-hero-copy">
                  <small>VOL. 01 / THE SCIENCE OF ANTICIPATION</small>
                  <h1>
                    Medicine.
                    <br />
                    <em>Before</em>
                    <br />
                    the crisis<span>.</span>
                  </h1>
                  <p>
                    A predictive intelligence system for the invisible
                    infrastructure of healthcare.
                  </p>
                  <button className="ed-cta" onClick={() => go("twin")}>
                    Explore the system <span>â†—</span>
                  </button>
                </div>
                <div className="ed-object">
                  <Suspense
                    fallback={
                      <div
                        style={{
                          minHeight: 400,
                          display: "grid",
                          placeItems: "center",
                        }}
                      >
                        Loading specimen...
                      </div>
                    }
                  >
                    <CapsuleOrbit onNavigate={go} />
                  </Suspense>
                  <small>FIG. 01 / CLICK THE CAPSULE TO HEAR ITS STORY</small>
                </div>
                <div className="ed-vertical">THE ANATOMY OF TOMORROW</div>
              </section>
              <div className="ed-marquee">
                <motion.div
                  animate={{ x: ["0%", "-50%"] }}
                  transition={{
                    duration: 24,
                    repeat: Infinity,
                    ease: "linear",
                  }}
                >
                  PREDICT / PRESERVE / REDISTRIBUTE / REPLENISH / PREDICT /
                  PRESERVE / REDISTRIBUTE / REPLENISH /{" "}
                </motion.div>
              </div>
              <section className="museum-explain">
                <div className="museum-kicker">
                  WHAT IS MEDNEXUS? <span />
                </div>
                <div className="museum-intro">
                  <h2>
                    Every medicine.
                    <br />A <em>future</em> worth
                    <br />
                    protecting.
                  </h2>
                  <p>
                    MEDNEXUS connects facilities, medicines and supply
                    operations to anticipate shortages, reduce avoidable expiry
                    and recommend where stock should move next. A predictive
                    intelligence system for the invisible infrastructure of
                    healthcare.
                  </p>
                </div>
                <div className="mn-care-grid">
                  {[
                    {
                      icon: Building2,
                      title: "See the system",
                      text: "Explore the simulated network of hospitals and warehouses.",
                      r: "twin",
                    },
                    {
                      icon: Activity,
                      title: "Predict shortages",
                      text: "Forecast demand and investigate stockout risk.",
                      r: "future",
                    },
                    {
                      icon: Clock3,
                      title: "Track time",
                      text: "Identify batches approaching expiry.",
                      r: "expiry",
                    },
                    {
                      icon: Truck,
                      title: "Move smarter",
                      text: "Explore proposed redistribution and procurement.",
                      r: "redistribution",
                    },
                  ].map((item, i) => (
                    <button
                      key={item.r}
                      onClick={() => go(item.r as AppRouteId)}
                    >
                      <span className="mn-care-icon">
                        <item.icon size={30} />
                      </span>
                      <small>0{i + 1} /</small>
                      <h3>{item.title}</h3>
                      <p>{item.text}</p>
                      <ArrowUpRight size={20} />
                    </button>
                  ))}
                </div>
                <div className="museum-landscape">
                  {["twin", "redistribution", "future"].map((r, i) => (
                    <div key={r}>
                      <img
                        src={"/india-care/" + r + ".webp"}
                        alt={
                          [
                            "Healthcare facility",
                            "Distribution logistics",
                            "Medicine supply",
                          ][i]
                        }
                        onError={(e) => {
                          e.currentTarget.style.display = "none";
                        }}
                      />
                      <span>{["CARE", "DISTRIBUTION", "MEDICINE"][i]}</span>
                    </div>
                  ))}
                </div>
                <p className="museum-disclaimer">
                  Simulated research data. Recommendations require human
                  approval.
                </p>
              </section>
            </>
          ) : (
            <>
              <section className={"ed-sector ed-" + route}>
                <div className="ed-sector-title">
                  <small>
                    STUDY / 0{sectors.findIndex((x) => x[0] === route) + 1} /{" "}
                    {s?.[1]}
                  </small>
                  <h1>
                    {s?.[2]}
                    <span>.</span>
                  </h1>
                  <p>{s?.[3]}</p>
                </div>
                <RealStudies
                  route={route}
                  facility={facility}
                  medicine={medicine}
                  facilities={fs}
                  onFacility={F}
                />
              </section>
              <div className="ed-context">
                <span>SHARED SPECIMEN</span>
                <select
                  aria-label="Medicine"
                  value={medicine}
                  onChange={(e) => M(e.target.value)}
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
                  onChange={(e) => F(e.target.value)}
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
              {error && <p role="alert">{error}</p>}
              <div className="ed-evidence">
                <Suspense
                  fallback={
                    <p role="status" aria-live="polite">
                      Loading research...
                    </p>
                  }
                >
                  {route === "twin" ? (
                    <Twin
                      onNavigate={go}
                      onInspectForecast={(f, m) => {
                        F(f);
                        M(m);
                        go("future");
                      }}
                    />
                  ) : (
                    <Evidence
                      route={route}
                      facility={facility}
                      medicine={medicine}
                      onSelect={(f, m) => {
                        F(f);
                        M(m);
                      }}
                    />
                  )}
                </Suspense>
              </div>
            </>
          )}
        </motion.main>
      </AnimatePresence>
      <Cortex facility={facility} medicine={medicine} />
      <footer className="ed-footer">
        MEDNEXUS / SIMULATED RESEARCH DATA / HUMAN APPROVAL REQUIRED
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AuthGate>
        <MednexusWorkspace />
      </AuthGate>
    </MotionConfig>
  );
}
