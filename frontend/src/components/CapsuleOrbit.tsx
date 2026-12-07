import { useState, useMemo } from "react";
import { Canvas } from "@react-three/fiber";
import {
  Environment,
  ContactShadows,
  Float,
  Lightformer,
} from "@react-three/drei";
import { motion } from "motion/react";
import { Building2, Activity, Clock3, Truck } from "lucide-react";
import * as THREE from "three";
import "./capsule-orbit.css";
function Pill() {
  const profile = useMemo(() => {
    const p = [new THREE.Vector2(0.66, 0), new THREE.Vector2(0.66, 0.75)];
    for (let i = 1; i <= 40; i++) {
      const a = (i * Math.PI) / 80;
      p.push(new THREE.Vector2(0.66 * Math.cos(a), 0.75 + 0.66 * Math.sin(a)));
    }
    return p;
  }, []);
  const grains = useMemo(() => {
    let seed = 123;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
    const g = new THREE.IcosahedronGeometry(0.065, 1);
    const m = new THREE.MeshStandardMaterial({
      color: "#cba675",
      roughness: 0.94,
    });
    const mesh = new THREE.InstancedMesh(g, m, 1400);
    const o = new THREE.Object3D();
    for (let i = 0; i < 1400; i++) {
      const y = 0.04 + rand() * 0.64;
      const r = 0.54 * Math.sqrt(rand());
      const a = rand() * Math.PI * 2;
      o.position.set(r * Math.cos(a), y, r * Math.sin(a));
      o.rotation.set(rand() * 6, rand() * 6, rand() * 6);
      o.scale.setScalar(0.5 + rand() * 0.85);
      o.updateMatrix();
      mesh.setMatrixAt(i, o.matrix);
      mesh.setColorAt(
        i,
        new THREE.Color().setHSL(
          0.09 + rand() * 0.035,
          0.32 + rand() * 0.2,
          0.48 + rand() * 0.22,
        ),
      );
    }
    return mesh;
  }, []);
  return (
    <group rotation={[0.12, 0, -0.48]}>
      <mesh rotation={[Math.PI, 0, 0]}>
        <latheGeometry args={[profile, 96]} />
        <meshPhysicalMaterial
          color="#a51c0c"
          roughness={0.16}
          clearcoat={1}
          clearcoatRoughness={0.08}
        />
      </mesh>
      <primitive object={grains} />
      <mesh>
        <latheGeometry args={[profile, 96]} />
        <meshPhysicalMaterial
          color="#fff0d7"
          transmission={0.97}
          thickness={0.13}
          roughness={0.07}
          ior={1.46}
          clearcoat={1}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.654, 0.025, 16, 96]} />
        <meshPhysicalMaterial color="#b13a20" roughness={0.19} clearcoat={1} />
      </mesh>
    </group>
  );
}
const story = [
  "Psst... click me!",
  "Hi! I am a little capsule.",
  "My journey begins in a warehouse.",
  "Some hospitals need me. Others have too many of me.",
  "Sometimes I expire before reaching someone.",
  "MEDNEXUS helps anticipate that moment.",
];
const features = [
  {
    id: "twin",
    Icon: Building2,
    title: "See the system",
    desc: "Explore facilities and medicine stock.",
  },
  {
    id: "future",
    Icon: Activity,
    title: "Predict shortages",
    desc: "Identify risks before they disrupt care.",
  },
  {
    id: "expiry",
    Icon: Clock3,
    title: "Track time",
    desc: "Monitor expiry and shelf life.",
  },
  {
    id: "redistribution",
    Icon: Truck,
    title: "Move smarter",
    desc: "Explore redistribution and procurement.",
  },
] as const;
export function CapsuleOrbit({
  onNavigate,
}: {
  onNavigate: (r: (typeof features)[number]["id"]) => void;
}) {
  const [step, S] = useState(0);
  return (
    <div className="co-root">
      <div className="co-art">
        <motion.div
          key={step}
          className="co-speech"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          aria-live="polite"
        >
          {story[step]}
        </motion.div>
        <button
          className="co-pill"
          aria-label="Continue capsule story"
          onClick={() => S((v) => (v + 1) % story.length)}
        >
          <Canvas dpr={[1, 1.5]} camera={{ position: [0, 0, 6.8], fov: 35 }}>
            <ambientLight intensity={0.8} />
            <directionalLight position={[3, 5, 5]} intensity={2} />
            <Environment resolution={128}>
              <Lightformer
                intensity={4}
                position={[-3, 3, 4]}
                scale={[2, 5, 1]}
              />
              <Lightformer
                intensity={2}
                position={[4, 1, 1]}
                scale={[1, 4, 1]}
              />
              <Lightformer intensity={1} position={[0, -2, 3]} scale={4} />
            </Environment>
            <Float speed={1.2} rotationIntensity={0.12} floatIntensity={0.18}>
              <Pill />
            </Float>
            <ContactShadows
              position={[0, -1.65, 0]}
              scale={6}
              opacity={0.32}
              blur={3}
              frames={1}
            />
          </Canvas>
        </button>
        <svg
          className="co-arc"
          viewBox="0 0 300 420"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path
            d="M 30 20 C 310 -30 350 390 40 400"
            fill="none"
            stroke="#a93222"
            strokeWidth="1"
          />
          <circle cx="218" cy="56" r="4" fill="#a93222" />
          <circle cx="263" cy="153" r="4" fill="#a93222" />
          <circle cx="258" cy="258" r="4" fill="#a93222" />
          <circle cx="198" cy="350" r="4" fill="#a93222" />
        </svg>
      </div>
      <div className="co-features">
        {features.map(({ id, Icon, title, desc }) => (
          <button key={id} onClick={() => onNavigate(id)}>
            <span className="co-icon">
              <Icon size={26} />
            </span>
            <span>
              <strong>{title}</strong>
              <span className="co-description">{desc}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
