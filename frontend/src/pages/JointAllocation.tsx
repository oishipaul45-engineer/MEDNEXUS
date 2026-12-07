import { useState } from "react";
import "./joint.css";
type Proposal = {
  facility_id?: string;
  medicine_id: string;
  recommended_order_units?: number;
  quantity?: number;
  estimated_cost_inr?: number;
  reason?: string;
  source_facility_id?: string;
  destination_facility_id?: string;
};
type Result = {
  budget_inr: number;
  procurement_cost_inr: number;
  procurement: Proposal[];
  transfers: Proposal[];
  deferred: Proposal[];
  limitations: string;
};
export function JointAllocation() {
  const [ids, setIds] = useState("MED-001,MED-002,MED-003");
  const [budget, setBudget] = useState(10000);
  const [h, setH] = useState(14);
  const [data, setData] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run() {
    setBusy(true);
    setError("");
    setData(null);
    try {
      const list = [
        ...new Set(
          ids
            .split(",")
            .map((x) => x.trim().toUpperCase())
            .filter(Boolean),
        ),
      ];
      if (
        !list.length ||
        list.length > 10 ||
        list.some((x) => !/^MED-\d{3}$/.test(x))
      )
        throw Error("Enter 1â€“10 valid medicine IDs.");
      if (!Number.isFinite(budget) || budget < 0)
        throw Error("Enter a nonnegative budget.");
      const q = new URLSearchParams({
        medicines: list.join(","),
        horizon_days: String(h),
        budget: String(budget),
      });
      const r = await fetch("/api/v1/intelligence/joint?" + q);
      if (!r.ok) throw Error(await r.text());
      setData(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const money = (v: number) =>
    v.toLocaleString("en-IN", { style: "currency", currency: "INR" });
  return (
    <section className="ja-panel">
      <small>FLUX / NETWORK PORTFOLIO</small>
      <h2>One network. Shared resources.</h2>
      <p>
        Allocate across medicines under a common procurement budget. Synthetic
        planning only.
      </p>
      <div className="ja-controls">
        <label>
          Medicine IDs
          <input
            value={ids}
            onChange={(e) => setIds(e.target.value)}
            disabled={busy}
          />
        </label>
        <label>
          Budget (INR)
          <input
            type="number"
            min="0"
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            disabled={busy}
          />
        </label>
        <label>
          Horizon
          <select
            value={h}
            onChange={(e) => setH(Number(e.target.value))}
            disabled={busy}
          >
            {[7, 14, 30].map((n) => (
              <option key={n} value={n}>
                {n} days
              </option>
            ))}
          </select>
        </label>
        <button disabled={busy} onClick={run}>
          {busy ? "ALLOCATING..." : "RUN JOINT ALLOCATION"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {data && (
        <>
          <div className="ja-metrics">
            <div>
              Proposed expenditure
              <strong>{money(data.procurement_cost_inr)}</strong>
            </div>
            <div>
              Remaining budget
              <strong>
                {money(data.budget_inr - data.procurement_cost_inr)}
              </strong>
            </div>
            <div>
              Deferred proposals<strong>{data.deferred.length}</strong>
            </div>
          </div>
          <progress
            max={data.budget_inr || 1}
            value={data.procurement_cost_inr}
          />
          {(
            [
              ["Procurement", data.procurement],
              ["Transfers", data.transfers],
              ["Deferred", data.deferred],
            ] as const
          ).map(([name, rows]) => (
            <details key={name} open={name === "Deferred"}>
              <summary>
                {name} ({rows.length})
              </summary>
              <div className="ja-table">
                <table>
                  <thead>
                    <tr>
                      <th>Medicine</th>
                      <th>Facility / route</th>
                      <th>Units</th>
                      <th>Cost / reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i}>
                        <td>{r.medicine_id}</td>
                        <td>
                          {r.facility_id ??
                            [r.source_facility_id, r.destination_facility_id]
                              .filter(Boolean)
                              .join(" â†’ ")}
                        </td>
                        <td>
                          {r.recommended_order_units ?? r.quantity ?? "â€”"}
                        </td>
                        <td>
                          {r.reason ??
                            (r.estimated_cost_inr != null
                              ? money(r.estimated_cost_inr)
                              : "â€”")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          ))}
          <p>{data.limitations}</p>
        </>
      )}
    </section>
  );
}
