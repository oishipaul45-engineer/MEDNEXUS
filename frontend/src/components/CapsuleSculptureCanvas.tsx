import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";

function CapsuleAssembly({ pointer }: { pointer: { x: number; y: number } }) {
  const groupRef = useRef<THREE.Group>(null);
  const granulesRef = useRef<THREE.InstancedMesh>(null);

  const granuleTransforms = useMemo(() => {
    const items: Array<{ pos: [number, number, number]; scale: number }> = [];
    // Deterministic Fibonacci-like spiral inside lower half of capsule
    const count = 24;
    for (let i = 0; i < count; i += 1) {
      const t = (i + 0.5) / count;
      const angle = i * 2.39996;
      const r = 0.22 + (i % 3) * 0.11;
      const y = -0.85 + t * 1.15;
      items.push({
        pos: [Math.cos(angle) * r, y, Math.sin(angle) * r],
        scale: 0.065 + (i % 4) * 0.015,
      });
    }
    return items;
  }, []);

  useEffect(() => {
    const mesh = granulesRef.current;
    if (!mesh) return;
    const dummy = new THREE.Object3D();
    granuleTransforms.forEach((g, idx) => {
      dummy.position.set(g.pos[0], g.pos[1], g.pos[2]);
      dummy.scale.setScalar(g.scale);
      dummy.updateMatrix();
      mesh.setMatrixAt(idx, dummy.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
  }, [granuleTransforms]);

  useFrame((state, delta) => {
    const g = groupRef.current;
    if (!g) return;
    const elapsed = state.clock.getElapsedTime();
    const targetX = 0.28 + pointer.y * 0.22;
    const targetZ = -0.32 - pointer.x * 0.18;
    g.rotation.x = THREE.MathUtils.lerp(
      g.rotation.x,
      targetX,
      Math.min(1, delta * 3.5),
    );
    g.rotation.z = THREE.MathUtils.lerp(
      g.rotation.z,
      targetZ,
      Math.min(1, delta * 3.5),
    );
    g.rotation.y += delta * 0.28;
    g.position.y = Math.sin(elapsed * 1.1) * 0.08;
  });

  return (
    <group ref={groupRef} rotation={[0.28, 0.3, -0.32]}>
      {/* Transparent outer pharmaceutical glass shell */}
      <mesh>
        <capsuleGeometry args={[0.78, 1.45, 24, 40]} />
        <meshPhysicalMaterial
          color="#FAF8F3"
          transparent
          opacity={0.28}
          roughness={0.08}
          metalness={0.05}
          clearcoat={1}
          clearcoatRoughness={0.06}
          depthWrite={false}
        />
      </mesh>

      {/* Upper opaque Vermilion cap */}
      <mesh position={[0, 0.44, 0]}>
        <cylinderGeometry args={[0.71, 0.71, 0.86, 36]} />
        <meshStandardMaterial
          color="#E94328"
          roughness={0.28}
          metalness={0.08}
        />
      </mesh>
      <mesh position={[0, 0.87, 0]}>
        <sphereGeometry args={[0.71, 36, 20, 0, Math.PI * 2, 0, Math.PI / 2]} />
        <meshStandardMaterial
          color="#E94328"
          roughness={0.28}
          metalness={0.08}
        />
      </mesh>

      {/* Lower translucent Surgical Green / Porcelain core */}
      <mesh position={[0, -0.44, 0]}>
        <cylinderGeometry args={[0.68, 0.68, 0.84, 36]} />
        <meshPhysicalMaterial
          color="#315B4C"
          transparent
          opacity={0.42}
          roughness={0.18}
          metalness={0.05}
        />
      </mesh>
      <mesh position={[0, -0.86, 0]}>
        <sphereGeometry
          args={[0.68, 36, 20, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2]}
        />
        <meshPhysicalMaterial
          color="#315B4C"
          transparent
          opacity={0.42}
          roughness={0.18}
          metalness={0.05}
        />
      </mesh>

      {/* Precision calibration collar rings */}
      <mesh position={[0, 0.01, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.8, 0.022, 16, 64]} />
        <meshStandardMaterial
          color="#191B19"
          roughness={0.3}
          metalness={0.65}
        />
      </mesh>
      <mesh position={[0, -0.05, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.82, 0.01, 12, 64]} />
        <meshStandardMaterial
          color="#E7B85C"
          roughness={0.25}
          metalness={0.75}
        />
      </mesh>

      {/* Instanced micro-granules inside transparent lower chamber */}
      <instancedMesh
        ref={granulesRef}
        args={[undefined, undefined, granuleTransforms.length]}
      >
        <sphereGeometry args={[1, 14, 14]} />
        <meshStandardMaterial
          color="#E7B85C"
          roughness={0.25}
          metalness={0.2}
        />
      </instancedMesh>
    </group>
  );
}

export function CapsuleSculptureCanvas() {
  const [pointer, setPointer] = useState({ x: 0, y: 0 });
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  return (
    <div
      onPointerMove={(e) => {
        if (reducedMotion) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        const y = ((e.clientY - rect.top) / rect.height) * 2 - 1;
        setPointer({ x, y });
      }}
      onPointerLeave={() => setPointer({ x: 0, y: 0 })}
      style={{
        width: "100%",
        height: "100%",
        minHeight: "420px",
        position: "relative",
        background:
          "radial-gradient(circle at 55% 45%, #272B27 0%, #191B19 72%)",
        border: "1px solid var(--border-dark)",
        borderRadius: "2px",
        overflow: "hidden",
      }}
      aria-label="Interactive 3D procedural pharmaceutical capsule sculpture"
    >
      <div
        className="mono-tag"
        style={{
          position: "absolute",
          top: "1rem",
          left: "1rem",
          zIndex: 2,
          color: "var(--ink-light-muted)",
        }}
      >
        FIG 01 // PROCEDURAL CAPSULE SPECIMEN — MOVE POINTER TO TILT
      </div>

      <Canvas
        dpr={[1, 1.5]}
        camera={{ position: [0, 0.2, 4.4], fov: 38 }}
        frameloop={reducedMotion ? "demand" : "always"}
      >
        <ambientLight intensity={0.65} />
        <directionalLight
          position={[4, 5, 4]}
          intensity={1.8}
          color="#FAF8F3"
        />
        <directionalLight
          position={[-4, -2, 3]}
          intensity={0.85}
          color="#E7B85C"
        />
        <pointLight position={[0, 3, -3]} intensity={0.9} color="#E94328" />
        <CapsuleAssembly pointer={pointer} />
      </Canvas>

      <div
        className="mono-tag"
        style={{
          position: "absolute",
          bottom: "0.85rem",
          right: "1rem",
          zIndex: 2,
          color: "var(--ink-light-muted)",
        }}
      >
        FEFO · PROBABILISTIC FORECAST · KOLKATA 25-NODE GRAPH
      </div>
    </div>
  );
}
