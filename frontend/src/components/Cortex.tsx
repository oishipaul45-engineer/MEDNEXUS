import { useEffect } from "react";
import { useState, useRef } from "react";
import "./cortex.css";

function formatEvidence(value: unknown, depth = 0): string {
  if (value === null || value === undefined) return "Unavailable";
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(3);
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value !== "object") return String(value);
  if (depth > 6) return "See source evidence";
  if (Array.isArray(value)) {
    if (!value.length) return "None";
    return (
      value
        .slice(0, 15)
        .map((v, i) => `${i + 1}. ${formatEvidence(v, depth + 1)}`)
        .join("\n") +
      (value.length > 15
        ? "\nAdditional records available in source sector."
        : "")
    );
  }
  return Object.entries(value)
    .map(([key, v]) => {
      const label = key
        .replace(/_/g, " ")
        .replace(/^./, (c) => c.toUpperCase());
      const formatted = formatEvidence(v, depth + 1);
      return `${label}: ${typeof v === "object" && v !== null ? "\n" : ""}${formatted}`;
    })
    .join("\n");
}

function downloadInvestigation(answer: string) {
  const report = [
    "MEDNEXUS / CORTEX",
    "INTELLIGENCE INVESTIGATION REPORT",
    new Date().toISOString(),
    "",
    answer,
    "",
    "Simulated research evidence. Human review required.",
  ].join("\n");
  const url = URL.createObjectURL(
    new Blob([report], { type: "text/plain;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "MEDNEXUS-CORTEX-report.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

type Props = { facility: string; medicine: string };

export default function Cortex({ facility, medicine }: Props) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        document
          .querySelector<HTMLButtonElement>('[aria-controls="cortex-panel"]')
          ?.focus();
      }
    };
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [open]);

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [budget, setBudget] = useState(10000);
  const lock = useRef(false);

  const memory = useRef({
    intent: "",
    horizon: 14,
    surge: 2,
    budget: 10000,
    medicines: [] as string[],
    context: "",
  });

  async function ask(q: string) {
    if (lock.current || !q.trim()) return;

    lock.current = true;
    setQuestion(q);
    setBusy(true);
    setAnswer("");

    const context = `${facility} / ${medicine}`;
    const text = q.toLowerCase();

    async function read(path: string) {
      const response = await fetch("/api/v1" + path, {
        signal: AbortSignal.timeout(90000),
      });

      if (!response.ok) {
        throw new Error(`API returned ${response.status}`);
      }

      return response.json();
    }

    const money = (value: unknown) =>
      typeof value === "number"
        ? value.toLocaleString("en-IN", {
            style: "currency",
            currency: "INR",
          })
        : "Unavailable";

    try {
      const previous = memory.current;
      const sameContext = previous.context === context;
      const followup =
        /what if|instead|reduce|increase|same|again|compare|now|change/.test(
          text,
        );

      const dayMatch = text.match(/(\d+)\s*days?/);
      const horizon = dayMatch
        ? Math.max(7, Math.min(30, Number(dayMatch[1])))
        : followup && sameContext
          ? previous.horizon
          : 14;

      const surgeMatch = text.match(/(\d+(?:\.\d+)?)\s*(?:x|times)/);
      const surge = surgeMatch
        ? Math.max(1, Math.min(3, Number(surgeMatch[1])))
        : /triple/.test(text)
          ? 3
          : /double/.test(text)
            ? 2
            : followup && sameContext
              ? previous.surge
              : 2;

      const budgetMatch = text.match(
        /(?:budget(?:\s+(?:of|to|is))?\s*[:=]?|inr|\u20b9|rs\.?)\s*([\d,]+(?:\.\d+)?)\s*(k|lakh|lac)?/,
      );

      let selectedBudget = budget;

      if (budgetMatch) {
        selectedBudget = Number(budgetMatch[1].replace(/,/g, ""));

        if (budgetMatch[2] === "k") selectedBudget *= 1000;
        if (/lakh|lac/.test(budgetMatch[2] || "")) {
          selectedBudget *= 100000;
        }
      }

      selectedBudget = Math.max(0, Math.min(1000000, selectedBudget));

      const explicitMedicines = [
        ...new Set(q.toUpperCase().match(/MED-\d{3}/g) || []),
      ];

      const medicines = explicitMedicines.length
        ? explicitMedicines.slice(0, 10)
        : followup && sameContext && previous.medicines.length
          ? previous.medicines
          : [medicine];

      let intent = "";

      if (
        /benchmark|accuracy|evaluation|model performance|scientific/.test(text)
      ) {
        intent = "evaluation";
      } else if (/budget|allocate|allocation|inr|\u20b9/.test(text)) {
        intent = "budget";
      } else if (
        /surge|crisis|double|triple|stress|intervention|\d+\s*x/.test(text)
      ) {
        intent = "crisis";
      } else if (/expiry|redistribut|procure|transfer|replenish/.test(text)) {
        intent = "supply";
      } else if (/network|urgent|hospital|priority/.test(text)) {
        intent = "network";
      } else if (/risk|shortage|forecast|why|stockout/.test(text)) {
        intent = "forecast";
      } else if (followup && sameContext) {
        intent = previous.intent;
      }

      let result = "";

      if (intent === "budget") {
        const query = new URLSearchParams({
          medicines: medicines.join(","),
          horizon_days: String(horizon),
          budget: String(selectedBudget),
        });

        const d = await read("/intelligence/joint?" + query);

        const orderUnits = (d.procurement || []).reduce(
          (sum: number, p: { recommended_order_units: number }) =>
            sum + p.recommended_order_units,
          0,
        );

        const transferUnits = (d.transfers || []).reduce(
          (sum: number, t: { quantity: number }) => sum + t.quantity,
          0,
        );

        result = [
          "OPTIMIZED BUDGET INTELLIGENCE",
          `Medicines: ${medicines.join(", ")}`,
          `Horizon: ${horizon} days`,
          `Budget: ${money(selectedBudget)}`,
          `Procurement expenditure: ${money(d.procurement_cost_inr)}`,
          `Remaining budget: ${money(selectedBudget - d.procurement_cost_inr)}`,
          `Procurement units: ${orderUnits}`,
          `Redistribution units: ${transferUnits}`,
          `Deferred proposals: ${d.deferred?.length ?? "Unavailable"}`,
          `Solver: ${d.solver_status ?? "Unavailable"}`,
          "",
          "RECOMMENDED ACTIONS",
          formatEvidence((d.procurement || []).slice(0, 5)),
          "",
          formatEvidence(d.limitations),
        ].join("\n");

        if (
          followup &&
          sameContext &&
          previous.intent === "budget" &&
          previous.budget !== selectedBudget &&
          previous.horizon === horizon &&
          previous.medicines.join(",") === medicines.join(",")
        ) {
          const oldQuery = new URLSearchParams(query);
          oldQuery.set("budget", String(previous.budget));

          const old = await read("/intelligence/joint?" + oldQuery);

          const oldUnits = (old.procurement || []).reduce(
            (sum: number, p: { recommended_order_units: number }) =>
              sum + p.recommended_order_units,
            0,
          );

          result += [
            "",
            "",
            "BUDGET COMPARISON",
            `Previous budget: ${money(previous.budget)}`,
            `New budget: ${money(selectedBudget)}`,
            `Previous procurement units: ${oldUnits}`,
            `New procurement units: ${orderUnits}`,
            `Change in procurement units: ${orderUnits - oldUnits}`,
          ].join("\n");
        }

        if (/surge|double|triple|stress|crisis/.test(text)) {
          result +=
            "\n\nNote: This allocation uses the standard forecast. The budget solver does not yet jointly optimize stressed demand.";
        }
      } else if (intent === "crisis") {
        const mid = medicines[0];

        const d = await read(
          `/intelligence/adaptive/${mid}?horizon_days=${horizon}&surge=${surge}&budget=${selectedBudget}`,
        );

        result = [
          "ADAPTIVE SCENARIO INVESTIGATION",
          `Medicine: ${mid}`,
          `Horizon: ${horizon} days`,
          `Demand multiplier: ${surge}x`,
          `Scenario budget: ${money(selectedBudget)}`,
          `Baseline fulfilled: ${formatEvidence(d.baseline_ledger?.fulfilled)}`,
          `Intervention fulfilled: ${formatEvidence(d.intervention_ledger?.fulfilled)}`,
          `Avoided shortage: ${formatEvidence(d.avoided)}`,
          `Procurement cost: ${money(d.procurement_cost)}`,
          `Transport cost: ${money(d.transport_cost)}`,
          "",
          "SCENARIO LIMITATIONS",
          formatEvidence(d.limitations),
        ].join("\n");
      } else if (intent === "evaluation") {
        const d = await read("/models/evaluation");

        result = [
          "SCIENTIFIC MODEL EVALUATION",
          formatEvidence(d),
          "",
          "Forecast error metrics are not clinical accuracy percentages.",
          "Results are based on simulated research data.",
        ].join("\n");
      } else if (intent === "supply") {
        const reports: string[] = [];

        for (const mid of medicines.slice(0, 3)) {
          const d = await read(
            `/intelligence/medicine/${mid}?horizon_days=${horizon}`,
          );

          reports.push(
            [
              `SUPPLY INTELLIGENCE: ${d.medicine_name}`,
              `Horizon: ${horizon} days`,
              `Transfer units: ${formatEvidence(d.summary?.proposed_transfer_units)}`,
              `Expected expiry: ${formatEvidence(d.summary?.expected_expiry_units)}`,
              `Procurement units: ${formatEvidence(d.summary?.recommended_procurement_units)}`,
              `Solver: ${d.solver_status}`,
              formatEvidence(d.limitations),
            ].join("\n"),
          );
        }

        result = reports.join("\n\n----------------\n\n");

        if (medicines.length > 3) {
          result += "\nShowing the first three medicines.";
        }
      } else if (intent === "network") {
        const d = await read(`/risk/network?horizon_days=${horizon}&limit=5`);

        result = "NETWORK PRIORITIES\n" + formatEvidence(d.items ?? d);
      } else if (intent === "forecast") {
        const mid = medicines[0];

        const [d, e] = await Promise.all([
          read(
            `/forecasts/medicine/${facility}/${mid}?horizon_days=${horizon}`,
          ),
          read(`/forecasts/explain/${facility}/${mid}?horizon_days=${horizon}`),
        ]);

        result = [
          "PREDICTIVE INTELLIGENCE",
          `Medicine: ${mid}`,
          `Facility: ${facility}`,
          `Horizon: ${horizon} days`,
          formatEvidence(d),
          "",
          "EXPLANATION",
          formatEvidence(e),
        ].join("\n");
      } else {
        result = [
          "CORTEX 2.0 / AVAILABLE INVESTIGATIONS",
          "",
          "Try:",
          "Forecast stockout risk for 30 days",
          "Budget 25000 for MED-001 and MED-002",
          "What if we reduce the budget to 10000?",
          "Simulate 1.5x demand stress for 14 days",
          "Compare expiry for MED-001 and MED-003",
          "Show scientific model evaluation",
          "",
          "CORTEX uses structured intent recognition and live computational evidence.",
        ].join("\n");
      }

      if (intent) {
        memory.current = {
          intent,
          horizon,
          surge,
          budget: selectedBudget,
          medicines,
          context,
        };
      }

      setBudget(selectedBudget);

      setAnswer(
        `CONTEXT: ${context}\n\n${result}\n\n` +
          "Simulated research evidence. Human approval required.",
      );
    } catch (e) {
      setAnswer(
        "Evidence unavailable: " +
          String(e) +
          ". Please retry when the backend is ready.",
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return (
    <>
      <button
        className="cx-launch"
        aria-expanded={open}
        aria-controls="cortex-panel"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="cx-orb" aria-hidden="true">
          <i className="cx-orbit cx-orbit-one" />
          <i className="cx-orbit cx-orbit-two" />
          <i className="cx-orbit cx-orbit-three" />
          <i className="cx-core" />
        </span>
        <span className="cx-brand-copy">
          <small>INTELLIGENCE / 09</small>
          <strong>CORTEX</strong>
          <span>{open ? "CLOSE INTERFACE" : "ASK THE SYSTEM"}</span>
        </span>
        <span className="cx-arrow" aria-hidden="true">
          {open ? "\u00d7" : "\u2197"}
        </span>
      </button>
      {open && (
        <section
          id="cortex-panel"
          className="cx-panel"
          role="dialog"
          aria-label="CORTEX intelligence assistant"
        >
          <header>
            <small>MEDNEXUS / INTELLIGENCE 09</small>
            <h2>CORTEX 2.0</h2>
            <p>Conversational supply-chain intelligence</p>
          </header>
          <p className="cx-context">
            {facility} / {medicine}
          </p>
          <div className="cx-options">
            {[
              "Explain stockout risk",
              "Network priorities",
              "Expiry and redistribution",
              "Budget allocation",
              "Double demand stress",
              "Scientific model evaluation",
            ].map((q) => (
              <button key={q} disabled={busy} onClick={() => ask(q)}>
                {q}
              </button>
            ))}
          </div>
          <label>
            Procurement budget (INR)
            <input
              type="number"
              min={0}
              max={1000000}
              value={budget}
              onChange={(e) =>
                setBudget(
                  Math.max(0, Math.min(1000000, Number(e.target.value) || 0)),
                )
              }
            />
          </label>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(question);
            }}
          >
            <label htmlFor="cx-question">Ask about the selected context</label>
            <input
              id="cx-question"
              maxLength={240}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Why is this medicine at risk?"
            />
            <button disabled={busy || !question.trim()} type="submit">
              {busy ? "Investigating..." : "Investigate"}
            </button>
          </form>
          <pre className="cx-answer" aria-live="polite" aria-busy={busy}>
            {busy
              ? "Retrieving computational evidence..."
              : answer || "Choose an investigation to begin."}
          </pre>
          {answer && !busy && (
            <div className="cx-report-actions">
              <button onClick={() => downloadInvestigation(answer)}>
                Export investigation
              </button>
              <button
                onClick={() => {
                  setAnswer("");
                  memory.current.intent = "";
                  memory.current.context = "";
                }}
              >
                Clear report
              </button>
            </div>
          )}
          <small>
            Evidence-driven assistant / Simulated research / Human review
            required
          </small>
        </section>
      )}
    </>
  );
}
