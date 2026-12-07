import { useEffect, useState } from "react";
import "./index.css";

const pages = [
  ["01", "Command Centre"],
  ["02", "Future Intelligence"],
  ["03", "Expiry Rescue"],
  ["04", "Redistribution"],
  ["05", "Procurement"],
  ["06", "Crisis Lab"],
  ["07", "Decision Room"],
  ["08", "Impact Lab"],
];

const positions = Array.from({length:25}, (_,i) => ({
  x: 65 + ((i * 137) % 650),
  y: 45 + ((i * 89) % 310)
}));

async function request(path: string) {
  const response = await fetch("/api/v1/" + path);
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}

export default function App({initialPage = "Command Centre", initialFacility = "FAC-HSP-01", initialMedicine = "MED-001"}: {initialPage?: string; initialFacility?: string; initialMedicine?: string}) {
  const [entered, setEntered] = useState(true);
  const [page, setPage] = useState(initialPage);
  const [health, setHealth] = useState(false);
  const [data, setData] = useState<any>(null);
  const [model, setModel] = useState<any>(null);
  const [medicine, setMedicine] = useState(initialMedicine);
  const [facility, setFacility] = useState(initialFacility);
  const [horizon, setHorizon] = useState(14);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(0);

  useEffect(() => {
    request("health").then(() => setHealth(true)).catch(() => {});
    request("network/summary").then(setData).catch(() => {});
    request("models/status").then(setModel).catch(() => {});
  }, []);

  useEffect(() => {
    if (!entered) return;
    let active = true;
    let path = "";

    if (page === "Future Intelligence")
      path = `forecasts/medicine/${facility}/${medicine}?horizon_days=${horizon}`;
    else if (["Expiry Rescue","Redistribution","Procurement","Decision Room"].includes(page))
      path = `intelligence/medicine/${medicine}?horizon_days=${horizon}`;
    else if (page === "Impact Lab")
      path = "models/evaluation";

    setResult(null);
    setError("");
    setLoading(Boolean(path));

    if (path) request(path)
      .then(value => { if(active) setResult(value); })
      .catch(e => { if(active) setError(e.message); })
      .finally(() => { if(active) setLoading(false); });

    return () => { active = false; };
  }, [entered,page,medicine,facility,horizon]);

  const network = (
    <svg viewBox="0 0 780 420" className="network">
      <defs>
        <pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse">
          <path d="M30 0H0V30" fill="none" stroke="#b8d9c5" strokeOpacity=".07"/>
        </pattern>
        <radialGradient id="glow">
          <stop offset="0" stopColor="#D5F36B" stopOpacity=".12"/>
          <stop offset="1" stopColor="#D5F36B" stopOpacity="0"/>
        </radialGradient>
      </defs>
      <rect width="780" height="420" fill="url(#grid)"/>
      <circle cx="390" cy="210" r="220" fill="url(#glow)"/>
      {positions.map((p,i) => (
        <g key={i}>
          <line x1={p.x} y1={p.y}
            x2={positions[(i+7)%25].x}
            y2={positions[(i+7)%25].y}
            className="connection"/>
          <line x1={p.x} y1={p.y}
            x2={positions[(i+1)%25].x}
            y2={positions[(i+1)%25].y}
            className="connection secondary"/>
        </g>
      ))}
      {positions.map((p,i) => (
        <g key={i} onClick={() => setSelected(i)}
          className="node" role="button" tabIndex={0}
          aria-label={`Select schematic node ${i+1}`}
          onKeyDown={e => {if(e.key==="Enter")setSelected(i)}}>
          <circle cx={p.x} cy={p.y} r={selected===i?24:15}
            fill="none" stroke="#D5F36B" opacity=".25"/>
          <circle cx={p.x} cy={p.y} r={selected===i?8:4}
            fill="#D5F36B"/>
          <text x={p.x+12} y={p.y-10} fill="#A8B9AE" fontSize="8">
            N{String(i+1).padStart(2,"0")}
          </text>
        </g>
      ))}
    </svg>
  );

  if (!entered) return (
    <main className="landing">
      <header className="landing-nav">
        <div className="brand"><span className="logo">+</span> MEDNEXUS<span className="dot">.</span></div>
        <span className="eyebrow">HEALTHCARE INTELLIGENCE / 001</span>
        <button onClick={()=>setEntered(true)}>Launch platform &#8599;</button>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="live-dot"/> PREDICTIVE SUPPLY INTELLIGENCE</div>
          <h1>Before<br/>the shelves<br/>run <em>empty.</em></h1>
          <p>Predict shortages. Rescue resources. Connect healthcare facilities before critical medicines become unavailable.</p>
          <button className="primary" onClick={()=>setEntered(true)}>Enter command centre <span>&#8599;</span></button>
        </div>
        <div className="hero-visual">
          <div className="visual-label">01 / HEALTHCARE NETWORK</div>
          {network}
          <div className="visual-bottom"><span>SIMULATED NETWORK</span><span>INDIA / KOLKATA</span></div>
        </div>
      </section>

      <section className="landing-stats">
        <div><small>01 / NETWORK</small><strong>25</strong><p>Simulated facilities</p></div>
        <div><small>02 / INVENTORY</small><strong>100</strong><p>Essential medicines</p></div>
        <div><small>03 / CONNECTIVITY</small><strong>258</strong><p>Transportation routes</p></div>
        <div><small>04 / INTELLIGENCE</small><strong>912.5K</strong><p>Research observations</p></div>
      </section>
      <footer>MEDNEXUS / RESEARCH PROTOTYPE <span>All healthcare records are simulated.</span></footer>
    </main>
  );

  return (
    <div className="workspace">
      <aside className="sidebar">
        <div className="brand" onClick={()=>setEntered(false)}><span className="logo">+</span> MEDNEXUS<span className="dot">.</span></div>
        <div className="sidebar-label">INTELLIGENCE WORKSPACE</div>
        <nav>
          {pages.map(([num,name])=>(
            <button key={name} className={page===name?"active":""} onClick={()=>setPage(name)}>
              <span>{num}</span>{name}<i>&#8599;</i>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <span className="live-dot"/>
          {health?"Backend connected":"Backend not connected"}
          <p>Simulation environment</p>
          <button onClick={()=>setEntered(false)}>Back to landing</button>
        </div>
      </aside>

      <main className="content">
        <header className="topbar">
          <span>MEDNEXUS / {page.toUpperCase()}</span>
          <span className="simulation-tag">RESEARCH MODE</span>
        </header>

        <div className="page-heading">
          <div><div className="eyebrow">HEALTHCARE SUPPLY INTELLIGENCE</div><h1>{page}<span>.</span></h1></div>
          <div className="date-label">KOLKATA<br/>NETWORK / IN</div>
        </div>

        {page==="Command Centre" ? <>
          <div className="metrics">
            {[
              ["Healthcare facilities","25"],
              ["Medicine catalogue","100"],
              ["Transport routes","258"],
              ["System status",health?"Online":"Offline"]
            ].map(([label,value])=>(
              <article key={label}><small>{label}</small><strong>{value}</strong><span>NETWORK OVERVIEW</span></article>
            ))}
          </div>

          <div className="command-grid">
            <section className="network-panel">
              <div className="panel-header"><span>01 / NETWORK TOPOLOGY</span><span>SCHEMATIC VIEW</span></div>
              <h2>Connected healthcare.</h2>
              {network}
              <div className="panel-header"><span>25 SIMULATED NODES</span><span>INTERACTIVE VIEW</span></div>
            </section>
            <section className="inspection">
              <div className="eyebrow">NODE INSPECTOR</div>
              <h2>Node {String(selected+1).padStart(2,"0")}</h2>
              <p>Interactive schematic preview. Facility mapping will be connected to live catalogue records.</p>
              <hr/>
              <small>FORECASTING ENGINE</small>
              <h3>{model?.selected_model_name || model?.selected_model || "Model status"}</h3>
              <button className="primary" onClick={()=>setPage("Future Intelligence")}>Explore forecasts &#8599;</button>
            </section>
          </div>
          <details className="details"><summary>Live network summary</summary><pre>{JSON.stringify(data,null,2)}</pre></details>
        </> : page==="Crisis Lab" ? (
          <section className="feature-panel">
            <div className="eyebrow">COUNTERFACTUAL SIMULATION</div>
            <h2>Explore alternative futures.</h2>
            <p>The crisis simulation engine is the next implementation milestone.</p>
            <div className="future-grid">{["No intervention","Procurement only","Optimized intervention"].map((name,i)=><article key={name}><small>FUTURE 0{i+1}</small><h3>{name}</h3><span>Awaiting simulation engine</span></article>)}</div>
          </section>
        ) : <>
          <div className="filters">
            <label>MEDICINE<input value={medicine} onChange={e=>setMedicine(e.target.value)}/></label>
            {page==="Future Intelligence" && <label>FACILITY<input value={facility} onChange={e=>setFacility(e.target.value)}/></label>}
            <label>FORECAST HORIZON<select value={horizon} onChange={e=>setHorizon(Number(e.target.value))}><option value={7}>7 days</option><option value={14}>14 days</option><option value={30}>30 days</option></select></label>
          </div>

          {loading && <div className="feature-panel"><div className="loader"/><h2>Computing intelligence...</h2></div>}
          {error && <div className="feature-panel"><h2>Data unavailable</h2><p>{error}. Check the backend and trained model.</p></div>}

          {result && <section className="feature-panel">
            <div className="eyebrow">COMPUTED INTELLIGENCE / LIVE API</div>
            <h2>{result.medicine_name || result.generic_name || page}</h2>

            {page==="Future Intelligence" && <>
              <div className="metrics">
                {[
                  ["Stockout probability",result.probability_of_stockout!=null?(result.probability_of_stockout*100).toFixed(1)+"%":"--"],
                  ["Expected demand",result.total_expected_demand??"--"],
                  ["Safety stock",result.recommended_safety_stock??"--"]
                ].map(([name,value])=><article key={name}><small>{name}</small><strong>{value}</strong></article>)}
              </div>
              {Array.isArray(result.daily_trajectory)&&<div className="forecast-chart">
                {result.daily_trajectory.map((d:any,i:number)=>{
                  const max=Math.max(1,...result.daily_trajectory.map((v:any)=>v.projected_available_inventory_mean||0));
                  return <div key={i}><span title={String(d.projected_available_inventory_mean)} style={{height:`${100*(d.projected_available_inventory_mean||0)/max}%`}}/><small>{i+1}</small></div>;
                })}
              </div>}
              <p>Projected available inventory by forecast day</p>
            </>}

            {result.summary && <div className="metrics">{Object.entries(result.summary).map(([key,value])=><article key={key}><small>{key.replaceAll("_"," ")}</small><strong>{String(value)}</strong></article>)}</div>}

            {(()=>{
              const records = page==="Expiry Rescue"?result.expiry_alerts:
                page==="Redistribution"?result.transfers:
                page==="Procurement"?result.procurement:
                page==="Decision Room"?result.transfers:null;
              if(!Array.isArray(records))return null;
              if(!records.length)return <p>No matching proposals for this medicine.</p>;
              const keys=Object.keys(records[0]).filter(k=>!["reason","capacity","batch_available","route_capacity"].includes(k)).slice(0,7);
              return <div className="table-wrap"><table><thead><tr>{keys.map(k=><th key={k}>{k.replaceAll("_"," ")}</th>)}</tr></thead><tbody>{records.map((r:any,i:number)=><tr key={i}>{keys.map(k=><td key={k}>{String(r[k]??"--")}</td>)}</tr>)}</tbody></table></div>;
            })()}

            <details className="details"><summary>Inspect computed evidence</summary><pre>{JSON.stringify(result,null,2)}</pre></details>
          </section>}
        </>}
        <footer>MEDNEXUS / HUMAN SUPERVISION REQUIRED <span>Simulated data only</span></footer>
      </main>
    </div>
  );
}

