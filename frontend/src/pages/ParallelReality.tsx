import { useState, useEffect } from "react";
import { apiClient } from "../services/apiClient";
import type { MedicineRecord } from "../types/api";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from "recharts";
type Result = {
  medicine: string;
  baseline: number;
  intervention: number;
  avoided: number;
  days: { day: number; baseline: number; intervention: number }[];
  transport_cost: number;
  procurement_cost: number;
  limitations: string;
};
export function ParallelReality({ medicine }: { medicine: string }) {
  const [h, H] = useState(14),
    [surge, S] = useState(1),
    [r, R] = useState<Result | null>(null),
    [busy, B] = useState(false),
    [err, E] = useState("");
  const [catalog, C] = useState<MedicineRecord[]>([]),
    [selected, M] = useState(medicine),
    [search, Q] = useState(""),
    [catalogError, CE] = useState("");
  useEffect(() => {
    const c = new AbortController();
    apiClient
      .getMedicines(100, 0, c.signal)
      .then((x) => C(x.items))
      .catch((e) => {
        if (!c.signal.aborted) CE(String(e));
      });
    return () => c.abort();
  }, []);
  const filtered = catalog.filter(
    (m) =>
      m.medicine_id === selected ||
      `${m.generic_name} ${m.medicine_id} ${m.strength}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  async function run() {
    B(true);
    E("");
    R(null);
    try {
      const x = await fetch(
        `/api/v1/intelligence/parallel/${encodeURIComponent(selected)}?horizon_days=${h}&surge=${surge}`,
      );
      if (!x.ok) throw Error(`HTTP ${x.status}`);
      R(await x.json());
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  return (
    <section className="ix-panel">
      <div className="ix-kicker">PARADOX / EXPERIMENTAL REPLAY</div>
      <h2>One crisis. Two futures.</h2>
      <div className="ix-controls">
        <label>
          Search medicines
          <input
            className="ed-input"
            value={search}
            disabled={busy}
            onChange={(e) => Q(e.target.value)}
            placeholder="Search name or medicine ID"
          />
        </label>
        <label>
          Medicine ({catalog.length} loaded)
          <select
            value={selected}
            disabled={busy}
            onChange={(e) => {
              M(e.target.value);
              R(null);
              E("");
            }}
          >
            {!catalog.some((m) => m.medicine_id === selected) && (
              <option value={selected}>{selected}</option>
            )}
            {filtered.map((m) => (
              <option key={m.medicine_id} value={m.medicine_id}>
                {m.generic_name} / {m.strength} / {m.medicine_id}
              </option>
            ))}
          </select>
        </label>
      </div>
      {catalogError && <p role="alert">Medicine catalogue: {catalogError}</p>}
      <div className="ix-controls">
        <label>
          Horizon
          <select
            value={h}
            disabled={busy}
            onChange={(e) => {
              H(Number(e.target.value));
              R(null);
            }}
          >
            {[7, 14, 30].map((d) => (
              <option key={d} value={d}>
                {d} days
              </option>
            ))}
          </select>
        </label>
        <label>
          Extra demand stress
          <select
            value={surge}
            disabled={busy}
            onChange={(e) => {
              S(Number(e.target.value));
              R(null);
            }}
          >
            {[1, 1.25, 1.5, 2].map((v) => (
              <option key={v} value={v}>
                {Math.round((v - 1) * 100)}%
              </option>
            ))}
          </select>
        </label>
        <button className="btn-primary" disabled={busy} onClick={run}>
          {busy ? "Computing..." : "Run Parallel Reality"}
        </button>
      </div>
      {err && <p role="alert">{err}</p>}
      {r && (
        <>
          <h3>{r.medicine}</h3>
          <div className="ix-metrics">
            {[
              ["Baseline unmet", r.baseline],
              ["Intervention unmet", r.intervention],
              ["Potential unmet units avoided", r.avoided],
              ["Proposed transport cost (INR)", r.transport_cost],
              ["Proposed purchase cost (INR)", r.procurement_cost],
            ].map(([k, v]) => (
              <div className="ix-metric" key={k}>
                <span>{k}</span>
                <strong>{Number(v).toFixed(1)}</strong>
              </div>
            ))}
          </div>
          <div style={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={r.days}>
                <XAxis dataKey="day" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line dataKey="baseline" stroke="#e94328" strokeWidth={3} />
                <Line dataKey="intervention" stroke="#315b4c" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p>{r.limitations}</p>
        </>
      )}
    </section>
  );
}
