import { ArrowRight, Play } from "lucide-react";
import { motion } from "motion/react";
import { lazy, Suspense, useEffect, useState } from "react";
import type { AppRouteId } from "../components/EditorialPrimitives";
import { apiClient } from "../services/apiClient";
import type {
  DatasetStatusResponse,
  ModelEvaluationResponse,
  ModelStatusResponse,
  NetworkSummaryResponse,
} from "../types/api";

const CapsuleSculptureCanvas = lazy(() =>
  import("../components/CapsuleSculptureCanvas").then((m) => ({
    default: m.CapsuleSculptureCanvas,
  })),
);

const STORY_CHAPTERS: ReadonlyArray<{
  code: string;
  title: string;
  summary: string;
  detail: string;
  target: AppRouteId;
  tone: "carbon" | "porcelain" | "surgical";
}> = [
  {
    code: "01 / PREDICT",
    title: "Predict medicine shortages before clinical shelves empty.",
    summary:
      "Leakage-safe 42-feature global forecasting and Croston-SBA intermittent modeling project 7-, 14-, and 30-day demand with Monte Carlo stockout probabilities.",
    detail:
      "Accounts for reserved emergency buffers, lead-time variance, and supplier reliability.",
    target: "future",
    tone: "carbon",
  },
  {
    code: "02 / PRESERVE",
    title: "Identify expiring resources across batch-level FEFO timelines.",
    summary:
      "Track individual manufacturing and expiration dates across all 25 facilities so short-dated biologicals and injectables are flagged before becoming confirmed waste.",
    detail:
      "Distinguishes projected expiry exposure from historical expired units.",
    target: "expiry",
    tone: "porcelain",
  },
  {
    code: "03 / REDISTRIBUTE",
    title:
      "Redistribute available inventory along verified cold-chain corridors.",
    summary:
      "Inspect 258 directed intra-Kolkata transfer routes with distance, travel time, capacity caps, and cold-chain compatibility between warehouses, hospitals, CHCs, and PHCs.",
    detail: "Prepared for Phase 4 SciPy MILP constrained optimization.",
    target: "redistribution",
    tone: "surgical",
  },
  {
    code: "04 / PROCURE",
    title: "Plan procurement intelligently around supplier lead-time risk.",
    summary:
      "Evaluate 10 simulated regional and national suppliers using empirical reliability scores, delay probabilities, and criticality-weighted safety stock targets.",
    detail:
      "Separates preliminary safety-stock recommendations from confirmed purchase orders.",
    target: "procurement",
    tone: "porcelain",
  },
  {
    code: "05 / COMPARE",
    title:
      "Compare alternative healthcare futures under structured crisis shocks.",
    summary:
      "Explore six reproducible crisis scenarios—outbreaks, trauma surges, supplier bottlenecks, monsoon transit blocks, expiry accumulation, and regional shortages.",
    detail:
      "Transparently surfaces counterfactual readiness without inventing impact numbers.",
    target: "crisis",
    tone: "carbon",
  },
];

export function LandingPage({
  onNavigate,
  onStartJudgeDemo,
}: {
  onNavigate: (route: AppRouteId) => void;
  onStartJudgeDemo: () => void;
}) {
  const [dataset, setDataset] = useState<DatasetStatusResponse | null>(null);
  const [summary, setSummary] = useState<NetworkSummaryResponse | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(
    null,
  );
  const [evaluation, setEvaluation] = useState<ModelEvaluationResponse | null>(
    null,
  );

  useEffect(() => {
    const ctrl = new AbortController();
    Promise.allSettled([
      apiClient.getDatasetStatus(ctrl.signal),
      apiClient.getNetworkSummary(ctrl.signal),
      apiClient.getModelStatus(ctrl.signal),
      apiClient.getModelEvaluation(ctrl.signal),
    ]).then(([ds, ns, ms, ev]) => {
      if (ds.status === "fulfilled") setDataset(ds.value);
      if (ns.status === "fulfilled") setSummary(ns.value);
      if (ms.status === "fulfilled") setModelStatus(ms.value);
      if (ev.status === "fulfilled") setEvaluation(ev.value);
    });
    return () => ctrl.abort();
  }, []);

  const selectedModel = modelStatus?.selected_model_name ?? null;
  const valWape =
    selectedModel && evaluation
      ? evaluation.validation_report.models[selectedModel]?.overall.wape
      : null;

  return (
    <div>
      {/* Hero Split-Screen */}
      <section
        style={{
          maxWidth: "1480px",
          margin: "0 auto",
          padding: "2.5rem 1.5rem 3.5rem",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))",
          gap: "2.5rem",
          alignItems: "stretch",
        }}
      >
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55 }}
          style={{
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            padding: "1rem 0",
          }}
        >
          <div>
            <div
              className="mono-tag"
              style={{ color: "var(--vermilion)", fontWeight: 600 }}
            >
              MEDNEXUS // PREDICTIVE MEDICINE SUPPLY INTELLIGENCE
            </div>

            <h1
              style={{
                margin: "1.1rem 0 1.4rem",
                fontSize: "clamp(2.8rem, 5.4vw, 5.1rem)",
                fontWeight: 600,
                letterSpacing: "-0.035em",
                lineHeight: 0.96,
              }}
            >
              The right medicine.
              <br />
              The right place.
              <br />
              <span
                style={{
                  fontFamily: "var(--font-serif)",
                  fontStyle: "italic",
                  fontWeight: 400,
                  color: "var(--vermilion)",
                }}
              >
                Before it&apos;s too late.
              </span>
            </h1>

            <p
              style={{
                maxWidth: "52ch",
                fontSize: "1.05rem",
                color: "var(--ink-muted)",
                margin: "0 0 2rem",
              }}
            >
              An editorial healthcare digital twin and probabilistic forecasting
              engine built for a 25-facility Kolkata supply network—connecting
              batch-level FEFO physics, intermittent demand modeling, and
              explainable risk triage.
            </p>

            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: "0.85rem",
                alignItems: "center",
              }}
            >
              <button
                type="button"
                className="btn-primary"
                onClick={() => onNavigate("twin")}
              >
                Launch Intelligence
                <ArrowRight size={15} strokeWidth={2} />
              </button>
              <button
                type="button"
                className="btn-vermilion"
                onClick={onStartJudgeDemo}
              >
                <Play size={14} strokeWidth={2} />
                Judge Demo (90s)
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => onNavigate("impact")}
              >
                Research &amp; Evaluation
              </button>
            </div>
          </div>

          <div
            style={{
              marginTop: "2.5rem",
              paddingTop: "1.15rem",
              borderTop: "1px solid var(--border-dark)",
              display: "grid",
              gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
              gap: "1rem",
            }}
          >
            <div>
              <div className="mono-tag">NETWORK</div>
              <div
                className="mono-value"
                style={{ fontSize: "1.35rem", fontWeight: 600 }}
              >
                {dataset
                  ? `${dataset.num_facilities} / ${dataset.num_medicines}`
                  : "25 / 100"}
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
                Simulated facilities / medicines
              </div>
            </div>
            <div>
              <div className="mono-tag">DAILY SERIES</div>
              <div
                className="mono-value"
                style={{ fontSize: "1.35rem", fontWeight: 600 }}
              >
                {dataset ? dataset.total_demand_records.toLocaleString() : "—"}
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
                {dataset?.preset
                  ? `${dataset.preset} preset (${dataset.num_days}d)`
                  : "SQLite records"}
              </div>
            </div>
            <div>
              <div className="mono-tag">SELECTED MODEL</div>
              <div
                className="mono-value"
                style={{ fontSize: "1.15rem", fontWeight: 600 }}
              >
                {selectedModel ?? "Untrained"}
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
                {valWape !== null
                  ? `Validation WAPE ${valWape.toFixed(4)}`
                  : "Awaiting model bundle"}
              </div>
            </div>
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.65, delay: 0.1 }}
        >
          <Suspense
            fallback={
              <div
                className="panel-carbon"
                style={{
                  height: "100%",
                  minHeight: "420px",
                  display: "grid",
                  placeItems: "center",
                }}
              >
                <span
                  className="mono-tag"
                  style={{ color: "var(--ink-light-muted)" }}
                >
                  INITIALIZING 3D CAPSULE SPECIMEN...
                </span>
              </div>
            }
          >
            <CapsuleSculptureCanvas />
          </Suspense>
        </motion.div>
      </section>

      {/* Live Measured Network Strip */}
      <section
        style={{
          borderTop: "1px solid var(--border-dark)",
          borderBottom: "1px solid var(--border-dark)",
          background: "var(--porcelain-elevated)",
        }}
      >
        <div
          style={{
            maxWidth: "1480px",
            margin: "0 auto",
            padding: "1.5rem",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
            gap: "1.25rem",
          }}
        >
          <div>
            <div className="mono-tag">HISTORICAL DEMAND</div>
            <div
              className="mono-value"
              style={{ fontSize: "1.5rem", fontWeight: 600 }}
            >
              {summary ? summary.total_demand_units.toLocaleString() : "—"}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
              Total simulated units requested
            </div>
          </div>
          <div>
            <div className="mono-tag">UNMET SHORTFALL</div>
            <div
              className="mono-value"
              style={{
                fontSize: "1.5rem",
                fontWeight: 600,
                color: "var(--vermilion)",
              }}
            >
              {summary ? summary.total_unmet_units.toLocaleString() : "—"}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
              Historical unfulfilled demand units
            </div>
          </div>
          <div>
            <div className="mono-tag">CONFIRMED EXPIRY WASTE</div>
            <div
              className="mono-value"
              style={{ fontSize: "1.5rem", fontWeight: 600, color: "#9A6B16" }}
            >
              {summary ? summary.total_expired_units.toLocaleString() : "—"}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
              Expired units across {summary?.expired_batches ?? "—"} batches
            </div>
          </div>
          <div>
            <div className="mono-tag">TRANSIT CORRIDORS</div>
            <div
              className="mono-value"
              style={{
                fontSize: "1.5rem",
                fontWeight: 600,
                color: "var(--surgical)",
              }}
            >
              {summary
                ? `${summary.available_routes} / ${summary.total_routes}`
                : "—"}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
              Available routes ({summary?.cold_chain_routes ?? "—"} cold-chain)
            </div>
          </div>
          <div>
            <div className="mono-tag">PROTOTYPE STATUS</div>
            <div
              className="mono-value"
              style={{ fontSize: "1.05rem", fontWeight: 600 }}
            >
              SIMULATED DATA ONLY
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-muted)" }}>
              Seed {dataset?.seed ?? "—"} · Non-clinical research prototype
            </div>
          </div>
        </div>
      </section>

      {/* Scroll-Driven Storytelling Chapters */}
      <section
        style={{
          maxWidth: "1480px",
          margin: "0 auto",
          padding: "3.5rem 1.5rem",
        }}
      >
        <div className="mono-tag" style={{ marginBottom: "1.25rem" }}>
          SYSTEM ARCHITECTURE NARRATIVE — FIVE INTERLOCKING CAPABILITIES
        </div>

        <div style={{ display: "grid", gap: "1.25rem" }}>
          {STORY_CHAPTERS.map((ch, idx) => {
            const isCarbon = ch.tone === "carbon";
            const isSurgical = ch.tone === "surgical";
            const bg = isCarbon
              ? "var(--carbon)"
              : isSurgical
                ? "var(--surgical)"
                : "var(--porcelain-elevated)";
            const fg =
              isCarbon || isSurgical ? "var(--porcelain)" : "var(--carbon)";
            const muted =
              isCarbon || isSurgical
                ? "rgba(243, 240, 232, 0.76)"
                : "var(--ink-muted)";

            return (
              <motion.article
                key={ch.code}
                initial={{ opacity: 0, y: 24 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.45, delay: idx * 0.04 }}
                style={{
                  background: bg,
                  color: fg,
                  border: "1px solid var(--border-dark)",
                  borderRadius: "2px",
                  padding: "2rem",
                  display: "grid",
                  gridTemplateColumns: "minmax(120px, 180px) 1fr auto",
                  gap: "1.5rem",
                  alignItems: "center",
                }}
              >
                <div
                  className="mono-tag"
                  style={{
                    color: isCarbon ? "var(--amber)" : muted,
                    fontWeight: 600,
                  }}
                >
                  {ch.code}
                </div>
                <div>
                  <h2
                    style={{
                      margin: "0 0 0.5rem",
                      fontSize: "clamp(1.35rem, 2.2vw, 1.85rem)",
                      letterSpacing: "-0.02em",
                    }}
                  >
                    {ch.title}
                  </h2>
                  <p
                    style={{
                      margin: "0 0 0.45rem",
                      color: muted,
                      maxWidth: "68ch",
                    }}
                  >
                    {ch.summary}
                  </p>
                  <div
                    className="mono-tag"
                    style={{ color: muted, fontSize: "0.68rem" }}
                  >
                    {ch.detail}
                  </div>
                </div>
                <div>
                  <button
                    type="button"
                    className={
                      isCarbon || isSurgical ? "btn-ghost-light" : "btn-ghost"
                    }
                    onClick={() => onNavigate(ch.target)}
                  >
                    Open Module
                    <ArrowRight size={14} />
                  </button>
                </div>
              </motion.article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
