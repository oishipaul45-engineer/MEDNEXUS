import { AlertTriangle, Info, Play, ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";

export type AppRouteId =
  | "landing"
  | "twin"
  | "future"
  | "expiry"
  | "redistribution"
  | "procurement"
  | "crisis"
  | "decision"
  | "impact";

export const NAV_ITEMS: ReadonlyArray<{
  id: AppRouteId;
  code: string;
  label: string;
}> = [
  { id: "landing", code: "00", label: "Overview" },
  { id: "twin", code: "01", label: "Digital Twin" },
  { id: "future", code: "02", label: "Future" },
  { id: "expiry", code: "03", label: "Expiry Rescue" },
  { id: "redistribution", code: "04", label: "Redistribution" },
  { id: "procurement", code: "05", label: "Procurement" },
  { id: "crisis", code: "06", label: "Crisis Lab" },
  { id: "decision", code: "07", label: "Decision Room" },
  { id: "impact", code: "08", label: "Impact Lab" },
];

export function TopNav({
  activeRoute,
  onNavigate,
  onStartJudgeDemo,
}: {
  activeRoute: AppRouteId;
  onNavigate: (route: AppRouteId) => void;
  onStartJudgeDemo: () => void;
}) {
  return (
    <header className="ed-nav">
      <div className="ed-nav-inner">
        <button
          type="button"
          className="ed-brand"
          onClick={() => onNavigate("landing")}
          aria-label="MEDNEXUS Home"
        >
          <span className="ed-brand-mark">MEDNEXUS</span>
          <span className="ed-brand-sub">KOLKATA // SIMULATED PROTOTYPE</span>
        </button>

        <nav className="ed-nav-links" aria-label="Primary sections">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className="ed-nav-btn"
              aria-current={activeRoute === item.id ? "page" : undefined}
              onClick={() => onNavigate(item.id)}
            >
              <span
                style={{
                  opacity: 0.55,
                  marginRight: "0.28rem",
                  fontFamily: "var(--font-mono)",
                  fontSize: "0.66rem",
                }}
              >
                {item.code}
              </span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="ed-nav-actions">
          <button
            type="button"
            className="btn-vermilion"
            style={{ padding: "0.45rem 0.85rem", fontSize: "0.75rem" }}
            onClick={onStartJudgeDemo}
          >
            <Play size={13} strokeWidth={2} />
            Judge Demo
          </button>
        </div>
      </div>
    </header>
  );
}

export function PageHeader({
  indexCode,
  eyebrow,
  title,
  serifAccent,
  lead,
  rightSlot,
}: {
  indexCode: string;
  eyebrow: string;
  title: string;
  serifAccent?: string;
  lead: string;
  rightSlot?: ReactNode;
}) {
  return (
    <div className="page-title-block">
      <div>
        <div className="mono-tag">
          SECTION {indexCode} — {eyebrow}
        </div>
        <h1 className="page-h1">
          {title} {serifAccent ? <em>{serifAccent}</em> : null}
        </h1>
        <p className="page-lead">{lead}</p>
      </div>
      {rightSlot ? <div>{rightSlot}</div> : null}
    </div>
  );
}

export function HonestBanner({
  title,
  message,
  variant = "amber",
}: {
  title: string;
  message: string;
  variant?: "amber" | "critical";
}) {
  return (
    <div
      className={`honest-banner ${variant === "critical" ? "critical" : ""}`}
      role="note"
    >
      {variant === "critical" ? (
        <ShieldAlert
          size={18}
          strokeWidth={1.7}
          style={{ color: "var(--vermilion)", flexShrink: 0, marginTop: "2px" }}
        />
      ) : (
        <AlertTriangle
          size={18}
          strokeWidth={1.7}
          style={{ color: "#9A6B16", flexShrink: 0, marginTop: "2px" }}
        />
      )}
      <div>
        <strong style={{ display: "block", marginBottom: "0.15rem" }}>
          {title}
        </strong>
        <span style={{ color: "var(--carbon)", opacity: 0.9 }}>{message}</span>
      </div>
    </div>
  );
}

export function RiskPill({ tier }: { tier: string }) {
  const norm = tier.toLowerCase();
  const cls =
    norm === "critical"
      ? "risk-critical"
      : norm === "high"
        ? "risk-high"
        : norm === "moderate"
          ? "risk-moderate"
          : "risk-low";
  return <span className={`risk-pill ${cls}`}>{norm}</span>;
}

export function StateFeedback({
  loading,
  error,
  empty,
  emptyMessage,
}: {
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  emptyMessage?: string;
}) {
  if (loading) {
    return (
      <div className="panel" style={{ padding: "2rem", textAlign: "center" }}>
        <span className="mono-tag">LOADING LIVE BACKEND TELEMETRY...</span>
      </div>
    );
  }
  if (error) {
    return (
      <div className="honest-banner critical" role="alert">
        <ShieldAlert
          size={18}
          strokeWidth={1.7}
          style={{ color: "var(--vermilion)", flexShrink: 0 }}
        />
        <div>
          <strong>API Request Error</strong>
          <div>{error}</div>
        </div>
      </div>
    );
  }
  if (empty) {
    return (
      <div
        className="panel"
        style={{
          padding: "1.75rem",
          display: "flex",
          alignItems: "center",
          gap: "0.75rem",
        }}
      >
        <Info
          size={18}
          strokeWidth={1.6}
          style={{ color: "var(--ink-muted)" }}
        />
        <span>
          {emptyMessage ?? "No matching records returned by backend."}
        </span>
      </div>
    );
  }
  return null;
}
