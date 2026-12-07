import { useState, useRef } from 'react';
import './cortex.css';

function formatEvidence(value: unknown, depth = 0): string {
  if (value === null || value === undefined) return 'Unavailable';
  if (typeof value === 'number') {
    return Number.isInteger(value) ? String(value) : value.toFixed(3);
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value !== 'object') return String(value);
  if (depth > 6) return 'See source evidence';
  if (Array.isArray(value)) {
    if (!value.length) return 'None';
    return value.slice(0, 15).map((v, i) =>
      `${i + 1}. ${formatEvidence(v, depth + 1)}`
    ).join('\n') + (value.length > 15 ? '\nAdditional records available in source sector.' : '');
  }
  return Object.entries(value).map(([key, v]) => {
    const label = key.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
    const formatted = formatEvidence(v, depth + 1);
    return `${label}: ${typeof v === 'object' && v !== null ? '\n' : ''}${formatted}`;
  }).join('\n');
}

function downloadInvestigation(answer: string) {
  const report = [
    'MEDNEXUS / CORTEX',
    'INTELLIGENCE INVESTIGATION REPORT',
    new Date().toISOString(),
    '',
    answer,
    '',
    'Simulated research evidence. Human review required.'
  ].join('\n');
  const url = URL.createObjectURL(new Blob([report], {type:'text/plain;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'MEDNEXUS-CORTEX-report.txt';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

 type Props = { facility: string; medicine: string };

export default function Cortex({facility, medicine}: Props) {
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const [budget, setBudget] = useState(10000);
  const lock = useRef(false);

  async function ask(q: string) {
    if (lock.current || !q.trim()) return;
    lock.current = true;
    setQuestion(q);
    setBusy(true);
    setAnswer('');
    const context = `${facility} / ${medicine}`;
    const base = '/api/v1';
    async function read(path: string) {
      const response = await fetch(base + path, {
        signal: AbortSignal.timeout(90000)
      });
      if (!response.ok) throw new Error(`API returned ${response.status}`);
      return response.json();
    }
    try {
      let result = '';
      const text = q.toLowerCase();
      if (/surge|crisis|double|stress|intervention/.test(text)) {
        const d = await read(`/intelligence/parallel/${medicine}?horizon_days=14&surge=2`);
        result = `PARALLEL REALITY\nDemand stress: 2x\nBaseline fulfilled: ${formatEvidence(d.baseline_ledger?.fulfilled)} units\nIntervention fulfilled: ${formatEvidence(d.intervention_ledger?.fulfilled)} units\nAvoided shortage: ${formatEvidence(d.avoided)}\nThis scenario assumes proposed replenishment arrives successfully.`;
      } else if (/budget|allocate|allocation/.test(text)) {
        const d = await read(`/intelligence/joint?medicines=${medicine}&horizon_days=14&budget=${budget}`);
        result = 'BUDGET ALLOCATION\n' + formatEvidence(d);
      } else if (/expiry|redistribut|procure|transfer|replenish/.test(text)) {
        const d = await read(`/intelligence/medicine/${medicine}?horizon_days=14`);
        result = `SUPPLY INTELLIGENCE\nMedicine: ${d.medicine_name}\nProposed transfers: ${d.summary?.proposed_transfer_units} units\nExpected expiry: ${d.summary?.expected_expiry_units} units\nRecommended procurement: ${d.summary?.recommended_procurement_units} units\nSolver: ${d.solver_status}\n${(d.limitations ?? []).join('\n')}`;
      } else if (/network|urgent|hospital|priority/.test(text)) {
        const d = await read('/risk/network?horizon_days=14&limit=5');
        result = 'NETWORK PRIORITIES\n' + formatEvidence(d.items ?? d);
      } else if (/risk|shortage|forecast|why|stockout/.test(text)) {
        const d = await read(`/forecasts/medicine/${facility}/${medicine}?horizon_days=14`);
        const e = await read(`/forecasts/explain/${facility}/${medicine}?horizon_days=14`);
        result = 'FORECAST EVIDENCE\n' + formatEvidence(d) + '\nEXPLANATION\n' + formatEvidence(e);
      } else {
        result = 'I can investigate stockout risk, network priorities, expiry, redistribution, procurement, budget allocation and demand stress. Please choose one of these topics.';
      }
      setAnswer(`CONTEXT: ${context}\n\n${result}\n\nSimulated research evidence. Human approval required.`);
    } catch (e) {
      setAnswer('Evidence unavailable: ' + String(e) + '. Please retry when the backend is ready.');
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return <>
    <button className="cx-launch" aria-expanded={open}
      aria-controls="cortex-panel" onClick={()=>setOpen(v=>!v)}>
      <span className="cx-orb" aria-hidden="true">
  <i className="cx-orbit cx-orbit-one"/>
  <i className="cx-orbit cx-orbit-two"/>
  <i className="cx-orbit cx-orbit-three"/>
  <i className="cx-core"/>
</span>
<span className="cx-brand-copy">
  <small>INTELLIGENCE / 09</small>
  <strong>CORTEX</strong>
  <span>{open ? 'CLOSE INTERFACE' : 'ASK THE SYSTEM'}</span>
</span>
<span className="cx-arrow" aria-hidden="true">
  {open ? '\u00d7' : '\u2197'}
</span>
    </button>
    {open && <section id="cortex-panel" className="cx-panel"
      aria-label="CORTEX intelligence assistant"
      onKeyDown={e=>{if(e.key==='Escape')setOpen(false)}}>
      <header><small>MEDNEXUS / INTELLIGENCE 09</small>
      <h2>CORTEX.</h2>
      <p>Context-aware decision intelligence</p></header>
      <p className="cx-context">{facility} / {medicine}</p>
      <div className="cx-options">
        {['Explain stockout risk','Network priorities','Expiry and redistribution','Budget allocation','Double demand stress'].map(q=>
          <button key={q} disabled={busy} onClick={()=>ask(q)}>{q}</button>
        )}
      </div>
      <label>Procurement budget (INR)
        <input type="number" min={0} max={1000000} value={budget}
          onChange={e=>setBudget(Math.max(0,Math.min(1000000,Number(e.target.value)||0)))}/>
      </label>
      <form onSubmit={e=>{e.preventDefault();ask(question)}}>
        <label htmlFor="cx-question">Ask about the selected context</label>
        <input id="cx-question" maxLength={240} value={question}
          onChange={e=>setQuestion(e.target.value)}
          placeholder="Why is this medicine at risk?"/>
        <button disabled={busy || !question.trim()} type="submit">
          {busy?'Investigating...':'Investigate'}
        </button>
      </form>
      <pre className="cx-answer" aria-live="polite" aria-busy={busy}>
        {busy?'Retrieving computational evidence...':answer||'Choose an investigation to begin.'}
      </pre>
      {answer && !busy && <div className="cx-report-actions">
  <button onClick={()=>downloadInvestigation(answer)}>
    Export investigation
  </button>
  <button onClick={()=>setAnswer('')}>Clear report</button>
</div>}
<small>Evidence-driven assistant / Simulated research / Human review required</small>
    </section>}
  </>;
}
