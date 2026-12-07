import {useState,useEffect,useMemo,useRef} from 'react';
import {Canvas,useFrame} from '@react-three/fiber';
import {Environment,OrbitControls,ContactShadows,Text} from '@react-three/drei';
import {motion} from 'motion/react';
import * as THREE from 'three';
import {apiClient} from '../services/apiClient';
import type {FacilityRecord} from '../types/api';
function Studio({children}:{children:React.ReactNode}){return <Canvas shadows dpr={[1,1.5]} camera={{position:[7,6,9],fov:37}}><ambientLight intensity={.7}/><directionalLight castShadow position={[3,8,5]} intensity={3} shadow-mapSize-width={1024} shadow-mapSize-height={1024}/><Environment resolution={128}><mesh position={[0,5,0]}><boxGeometry args={[8,.1,5]}/><meshBasicMaterial color="#fff7e8"/></mesh><mesh position={[-5,1,0]}><boxGeometry args={[.1,6,5]}/><meshBasicMaterial color="#ffffff"/></mesh></Environment>{children}<OrbitControls enablePan={false} minDistance={4} maxDistance={19}/></Canvas>}
function Shell({upper,open}:{upper:boolean;open:boolean}){const ref=useRef<THREE.Mesh>(null);const points=useMemo(()=>{const p=[new THREE.Vector2(.68,0),new THREE.Vector2(.68,.65)];for(let i=1;i<=24;i++){const a=i*Math.PI/48;p.push(new THREE.Vector2(.68*Math.cos(a),.65+.68*Math.sin(a)))}return p},[]);useFrame((_,dt)=>{if(ref.current)ref.current.position.y=THREE.MathUtils.damp(ref.current.position.y,(upper?1:-1)*(open?.65:.015),5,dt)});return <mesh ref={ref} rotation={[upper?0:Math.PI,0,0]} castShadow><latheGeometry args={[points,64]}/><meshPhysicalMaterial color={upper?'#f6d7a2':'#a92e20'} roughness={.24} metalness={0} transmission={upper?.62:.08} thickness={.12} clearcoat={.6} side={THREE.DoubleSide}/></mesh>}
function FractureCapsule({broken}:{broken:boolean}){
  const root=useRef<THREE.Group>(null);
  const grains=useRef<THREE.InstancedMesh>(null);
  const fragments=useRef<(THREE.Mesh|null)[]>([]);
  const progress=useRef(0);

  const dummy=useMemo(()=>new THREE.Object3D(),[]);

  const particles=useMemo(()=>{
    let seed=42;
    const rand=()=>{
      seed=(seed*1664525+1013904223)>>>0;
      return seed/4294967296;
    };

    return Array.from({length:900},()=>{
      const a=rand()*Math.PI*2;
      const r=Math.sqrt(rand())*.55;
      const y=.08+rand()*.78;
      return {
        x:Math.cos(a)*r,
        y,
        z:Math.sin(a)*r,
        vx:Math.cos(a)*(1.2+rand()*2.4),
        vy:.4+rand()*2.2,
        vz:Math.sin(a)*(1.2+rand()*2.4),
        size:.022+rand()*.025
      };
    });
  },[]);

  const pieces=useMemo(()=>{
    const profile=[
      new THREE.Vector2(.68,0),
      new THREE.Vector2(.68,.65)
    ];

    for(let i=1;i<=24;i++){
      const a=i*Math.PI/48;
      profile.push(new THREE.Vector2(
        .68*Math.cos(a),
        .65+.68*Math.sin(a)
      ));
    }

    return Array.from({length:16},(_,i)=>{
      const angle=i*Math.PI*2/16;
      return {
        angle,
        geometry:new THREE.LatheGeometry(
          profile,8,angle,Math.PI*2/16
        )
      };
    });
  },[]);

  useEffect(()=>{
    return ()=>pieces.forEach(p=>p.geometry.dispose());
  },[pieces]);

  useFrame(({clock},dt)=>{
    const t=clock.elapsedTime;

    progress.current=THREE.MathUtils.damp(
      progress.current,broken?1:0,2.5,dt
    );

    const q=progress.current;
    const burst=1-Math.pow(1-q,3);

    if(root.current){
      root.current.position.y=Math.sin(t*1.4)*.09;
      root.current.rotation.z=-.48+Math.sin(t*.65)*.035;
      root.current.rotation.y=Math.sin(t*.5)*.13;
    }

    fragments.current.forEach((mesh,i)=>{
      if(!mesh)return;
      const a=pieces[i].angle+Math.PI/16;

      mesh.position.set(
        Math.sin(a)*burst*1.45,
        burst*(.5+i%3*.13),
        Math.cos(a)*burst*1.45
      );

      mesh.rotation.set(
        burst*Math.cos(a)*.8,
        burst*Math.sin(a)*.6,
        burst*(i%2?-.65:.65)
      );
    });

    if(grains.current){
      particles.forEach((p,i)=>{
        dummy.position.set(
          p.x+p.vx*burst*.62,
          p.y+p.vy*burst*.65-burst*burst*.65,
          p.z+p.vz*burst*.62
        );

        dummy.position.y+=
          Math.sin(t*1.8+i)*.035*burst;

        dummy.rotation.set(
          i*.7+t*burst*.2,
          i*.3,
          i*.9
        );

        dummy.scale.setScalar(p.size);
        dummy.updateMatrix();
        grains.current!.setMatrixAt(i,dummy.matrix);
      });

      grains.current.instanceMatrix.needsUpdate=true;
    }
  });

  return (
    <group ref={root} scale={1.65}>
      <Shell upper={false} open={false}/>

      {pieces.map((p,i)=>(
        <mesh
          key={i}
          ref={el=>{fragments.current[i]=el}}
          geometry={p.geometry}
        >
          <meshPhysicalMaterial
            color="#f5dfbd"
            transmission={.92}
            thickness={.065}
            roughness={.075}
            metalness={0}
            ior={1.45}
            clearcoat={1}
            clearcoatRoughness={.04}
            side={THREE.DoubleSide}
          />
        </mesh>
      ))}

      <instancedMesh
        ref={grains}
        args={[undefined,undefined,particles.length]}
        frustumCulled={false}
      >
        <icosahedronGeometry args={[1,1]}/>
        <meshStandardMaterial
          color="#d4b17a"
          roughness={.86}
        />
      </instancedMesh>
    </group>
  );
}

export function Sculpture(){
  const [step,setStep]=useState(0);

  const dialogue=[
    "Psst... click me!",
    "Look! There is more to me than meets the eye.",
    "My journey begins in a warehouse...",
    "Some hospitals need me. Others have too many of me.",
    "Sometimes, I expire before reaching someone who needs me.",
    "What if we could predict that before it happens?",
    "That is why MEDNEXUS exists."
  ];

  const advance=()=>setStep(s=>(s+1)%dialogue.length);

  return (
    <div
      className="mat-capsule"
      style={{
        position:'relative',
        minHeight:520,
        overflow:'visible'
      }}
    >
      <div
        role="button"
        tabIndex={0}
        aria-label="Continue capsule story"
        onClick={advance}
        onKeyDown={e=>{
          if(e.key==='Enter'||e.key===' '){
            e.preventDefault();
            advance();
          }
        }}
        style={{
          position:'relative',
          width:'100%',
          minHeight:520,
          cursor:'pointer'
        }}
      >
        <motion.div
          key={step}
          initial={{opacity:0,y:10}}
          animate={{opacity:1,y:0}}
          transition={{duration:.65}}
          aria-live="polite"
          style={{
            position:'absolute',
            top:0,
            left:'4%',
            width:'92%',
            zIndex:10,
            textAlign:'center',
            fontFamily:'Segoe Script, Brush Script MT, cursive',
            fontSize:'clamp(23px,2.6vw,38px)',
            lineHeight:1.35,
            color:'#713b2b',
            pointerEvents:'none'
          }}
        >
          {dialogue[step]}
          <div style={{
            fontFamily:'monospace',
            fontSize:10,
            letterSpacing:2,
            marginTop:10,
            opacity:.55
          }}>
            {step===0?'':step===6?'CLICK TO REASSEMBLE':'CLICK TO CONTINUE'}
          </div>
        </motion.div>

        <div style={{
          position:'absolute',
          inset:'20% 0 0',
          minHeight:410
        }}>
          <Studio>
            <FractureCapsule broken={step!==0}/>
            <ContactShadows
              position={[0,-2.5,0]}
              opacity={.22}
              scale={12}
              blur={4}
              resolution={256}
            />
          </Studio>
        </div>
      </div>
    </div>
  );
}
function Block({p,size,color='#e5dfd0'}:{p:[number,number,number];size:[number,number,number];color?:string}){return <mesh position={p} castShadow receiveShadow><boxGeometry args={size}/><meshStandardMaterial color={color} roughness={.65}/></mesh>}
function Building({f,x,z,onPick}:{f:FacilityRecord;x:number;z:number;onPick:()=>void}){const h=f.facility_type==='hospital'?1.6:f.facility_type==='warehouse'?.65:1;return <group position={[x,0,z]} onClick={e=>{e.stopPropagation();onPick()}}><Block p={[0,h/2,0]} size={[1.1,h,.8]}/><Block p={[0,h+.06,0]} size={[1.18,.12,.88]} color="#8e9a8b"/><Block p={[0,.2,.47]} size={[.3,.4,.12]} color="#40575c"/>{Array.from({length:Math.floor(h/.28)},(_,r)=><group key={r}>{[-.36,0,.36].map(c=><Block key={c} p={[c,.28+r*.25,.41]} size={[.19,.13,.025]} color="#52717b"/>)}</group>)}<Block p={[0,h+.14,.1]} size={[.35,.08,.35]} color="#b6402c"/></group>}
function City({facilities,onFacility}:{facilities:FacilityRecord[];onFacility:(id:string)=>void}){return <><Block p={[0,-.15,0]} size={[9,.3,9]} color="#a6b49a"/>{[-3,-1,1,3].map(x=><group key={x}><Block p={[x,.01,0]} size={[.35,.03,9]} color="#555b59"/><Block p={[0,.02,x]} size={[9,.03,.35]} color="#555b59"/></group>)}{facilities.slice(0,25).map((f,i)=><Building key={f.facility_id} f={f} x={-4+i%5*2} z={-4+Math.floor(i/5)*2} onPick={()=>onFacility(f.facility_id)}/>)}{Array.from({length:20},(_,i)=><group key={i} position={[-4+i%5*2+.65,0,-4+Math.floor(i/5)*2+.6]}><mesh position={[0,.2,0]}><cylinderGeometry args={[.035,.045,.4,8]}/><meshStandardMaterial color="#765a3b"/></mesh><mesh position={[0,.43,0]}><icosahedronGeometry args={[.22,1]}/><meshStandardMaterial color="#52734a"/></mesh></group>)}</>}
function Clock({day}:{day:number}){return <group rotation={[-.12,0,0]}><mesh rotation={[Math.PI/2,0,0]}><cylinderGeometry args={[2.4,2.4,.35,96]}/><meshStandardMaterial color="#9a7035" metalness={.8} roughness={.3}/></mesh><mesh position={[0,0,.2]}><circleGeometry args={[2.23,96]}/><meshStandardMaterial color="#f7ecd0"/></mesh>{Array.from({length:60},(_,i)=><group key={i} rotation={[0,0,-i*Math.PI/30]}><Block p={[0,2.08,.23]} size={[i%5?.025:.06,i%5?.1:.22,.04]} color="#44351f"/></group>)}{['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI'].map((n,i)=><Text key={n} position={[Math.sin(i*Math.PI/6)*1.72,Math.cos(i*Math.PI/6)*1.72,.25]} fontSize={.25} color="#44351f">{n}</Text>)}<group rotation={[0,0,-day*Math.PI/15]}><Block p={[0,.8,.32]} size={[.09,1.65,.06]} color="#a13726"/></group><group rotation={[0,0,-day*Math.PI/90]}><Block p={[0,.55,.35]} size={[.15,1.1,.06]} color="#332b20"/></group><mesh position={[0,0,.4]}><sphereGeometry args={[.13,24,16]}/><meshStandardMaterial color="#b68a44" metalness={.8}/></mesh></group>}
function Truck({moving}:{moving:boolean}){const r=useRef<THREE.Group>(null);useFrame(({clock})=>{if(r.current)r.current.position.x=moving?-3.5+(clock.elapsedTime*.7)%7:-3.5});return <group ref={r}><Block p={[0,.43,0]} size={[1.25,.65,.7]} color="#e7e2d7"/><Block p={[.88,.35,0]} size={[.5,.55,.7]} color="#b63d29"/><Block p={[1.14,.45,0]} size={[.025,.22,.58]} color="#47606a"/>{[-.45,.85].flatMap(x=>[-.36,.36].map(z=><mesh key={`${x}-${z}`} position={[x,.16,z]} rotation={[Math.PI/2,0,0]}><cylinderGeometry args={[.17,.17,.13,24]}/><meshStandardMaterial color="#252525"/></mesh>))}</group>}
function Logistics({moving}:{moving:boolean}){return <><Block p={[0,-.12,0]} size={[10,.24,5]} color="#b7b6a6"/><Block p={[0,.01,0]} size={[10,.03,1.6]} color="#4b5050"/>{Array.from({length:10},(_,i)=><Block key={i} p={[-4.5+i,.04,0]} size={[.5,.02,.035]} color="#f5e4ae"/>)}{[-3.5,3.5].map(x=><group key={x} position={[x,0,-1.5]}><Block p={[0,.7,0]} size={[2,1.4,1.5]}/><Block p={[0,1.45,0]} size={[2.2,.1,1.7]} color="#71888c"/>{[-.6,0,.6].map(a=><Block key={a} p={[a,.4,.76]} size={[.4,.8,.05]} color="#4b5d63"/>)}</group>)}<Truck moving={moving}/></>}
export function Plate({route,facility,medicine,facilities,onFacility}:{route:string;facility:string;medicine:string;facilities:FacilityRecord[];onFacility:(id:string)=>void}){const [day,D]=useState(0),[expiry,X]=useState<any[]>([]),[risk,R]=useState<any[]>([]),[evals,V]=useState<any>(null),[plan,P]=useState<any>(null),[err,E]=useState('');useEffect(()=>{const c=new AbortController();E('');X([]);R([]);V(null);P(null);let task:Promise<unknown>|undefined;if(route==='expiry')task=apiClient.getExpiryBatches({facility_id:facility,days_horizon:90,limit:100},c.signal).then(v=>X(v.items));if(route==='decision')task=apiClient.getFacilityRisk(facility,14,20,c.signal).then(v=>R((v as any).items??[]));if(route==='impact')task=apiClient.getModelEvaluation(c.signal).then(V);if(route==='redistribution'||route==='procurement')task=fetch(`/api/v1/intelligence/medicine/${medicine}?horizon_days=14`,{signal:c.signal}).then(r=>{if(!r.ok)throw Error(`HTTP ${r.status}`);return r.json()}).then(P);task?.catch(e=>{if(!c.signal.aborted)E(String(e))});return()=>c.abort()},[route,facility,medicine]);const exp=expiry.filter(x=>x.medicine_id===medicine&&x.days_to_expiry>=0&&x.days_to_expiry<=day);const models=Object.entries(evals?.validation_report?.models??{}) as [string,any][];const transfers=plan?.transfers??[];return <div className="mat-study"><div className="mat-stage"><Studio>{route==='twin'?<City facilities={facilities} onFacility={onFacility}/>:route==='expiry'?<Clock day={day}/>:route==='redistribution'||route==='procurement'?<Logistics moving={route==='redistribution'?transfers.length>0:(plan?.procurement?.length??0)>0}/>:route==='decision'?<group><Block p={[0,-.3,0]} size={[5,.6,3]} color="#353b39"/>{risk.slice(0,8).map((r,i)=><group key={i} position={[-1.75+i%4*1.15,0,-.7+Math.floor(i/4)*1.4]}><mesh position={[0,.15,0]}><cylinderGeometry args={[.38,.45,.3,40]}/><meshStandardMaterial color="#a6a39a" metalness={.7}/></mesh><mesh position={[0,.34,0]}><sphereGeometry args={[.23,24,16]}/><meshStandardMaterial color={r.probability_of_stockout>.5?'#d43b24':'#8aa274'} emissive={r.probability_of_stockout>.5?'#a51c0b':'#263d20'} emissiveIntensity={.6}/></mesh><Text rotation={[-Math.PI/2,0,0]} position={[0,.02,.48]} fontSize={.15} color="white">{Math.round(r.probability_of_stockout*100)}%</Text></group>)}</group>:route==='impact'?<group><Block p={[0,-.12,0]} size={[6,.24,3]} color="#b9b0a1"/>{models.map(([n,v],i)=>{const h=Math.max(.02,Number(v.overall?.wape??0)*2);return <group key={n} position={[-2.2+i*1.1,0,0]}><mesh position={[0,h/2,0]}><boxGeometry args={[.7,h,1.2]}/><meshPhysicalMaterial color="#8374a6" transparent opacity={.65} roughness={.12} metalness={.2}/></mesh><Text position={[0,h+.2,0]} fontSize={.17} color="#30243f">{Number(v.overall?.wape??0).toFixed(3)}</Text></group>})}</group>:<group rotation={[0,0,-.5]}><Shell upper open={route==='future'}/><Shell upper={false} open={route==='future'}/></group>}</Studio></div>{route==='expiry'&&<><label>Advance simulated time: {day} days<input type="range" min="0" max="90" value={day} onChange={e=>D(+e.target.value)}/></label><p>{exp.reduce((a,b)=>a+b.available_qty,0)} units in returned batches reaching expiry by this day (before consumption).</p></>}{route==='twin'&&<p>Architectural model / select a facility building. Layout is schematic, not geographic.</p>}{route==='redistribution'&&<p>{plan?`${transfers.length} proposed transfers. Vehicle motion illustrates a proposal, not a live shipment.`:'Loading proposals...'}</p>}{route==='procurement'&&<p>{plan?`${plan.procurement?.length??0} proposed orders. Illustrative transport model.`:'Loading orders...'}</p>}{route==='decision'&&<p>Instrument lamps show the first eight returned facility risk cases. Red: probability above 50%.</p>}{route==='impact'&&<p>Glass columns: validation WAPE by model, in API order. Lower is better.</p>}{route==='crisis'&&<p>Use the simulation controls in the evidence workspace below.</p>}{err&&<p role="alert">{err}</p>}</div>}
