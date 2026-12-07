import { OrbitControls, Text } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type { FacilityRecord, TransportationRouteRecord } from "../types/api";

export interface FacilityNodeMeta {
  facility: FacilityRecord;
  pos: [number, number, number];
  riskScore: number;
  riskTier: "critical" | "high" | "moderate" | "low";
  stockoutProb: number;
}

const RISK_COLORS: Record<"critical" | "high" | "moderate" | "low", string> = {
  critical: "#E94328",
  high: "#E7B85C",
  moderate: "#D4A84F",
  low: "#315B4C",
};

export function projectToScene(
  lat: number,
  lon: number,
): [number, number, number] {
  // Kolkata centroid ~ (22.55, 88.36); 1 deg lat ~ 111 km, 1 deg lon ~ 102 km
  const x = (lon - 88.36) * 102.0 * 1.15;
  const z = -(lat - 22.55) * 111.0 * 1.15;
  return [x, 0, z];
}

function FacilityBuilding({
  node,
  selected,
  onSelect,
}: {
  node: FacilityNodeMeta;
  selected: boolean;
  onSelect: (id: string) => void;
}) {
  const ftype = node.facility.facility_type;
  const color = RISK_COLORS[node.riskTier];
  const baseColor = selected ? "#FAF8F3" : color;
  const [hovered, setHovered] = useState(false);

  return (
    <group
      position={node.pos}
      onClick={(e) => {
        e.stopPropagation();
        onSelect(node.facility.facility_id);
      }}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={() => {
        setHovered(false);
        document.body.style.cursor = "auto";
      }}
    >
      {/* Selection / Risk plinth ring */}
      <mesh position={[0, 0.03, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.72, selected || hovered ? 0.96 : 0.84, 24]} />
        <meshBasicMaterial
          color={selected ? "#E94328" : color}
          side={THREE.DoubleSide}
        />
      </mesh>

      {ftype === "warehouse" && (
        <group>
          {/* Wide multi-bay depot */}
          <mesh position={[0, 0.38, 0]}>
            <boxGeometry args={[1.25, 0.76, 0.95]} />
            <meshStandardMaterial
              color={baseColor}
              roughness={0.45}
              metalness={0.15}
            />
          </mesh>
          {/* Roof monitor */}
          <mesh position={[0, 0.84, 0]}>
            <boxGeometry args={[0.92, 0.16, 0.42]} />
            <meshStandardMaterial
              color="#191B19"
              roughness={0.4}
              metalness={0.3}
            />
          </mesh>
          {/* Cold-chain tank */}
          <mesh position={[0.45, 0.48, 0.35]}>
            <cylinderGeometry args={[0.16, 0.16, 0.96, 16]} />
            <meshStandardMaterial
              color="#FAF8F3"
              roughness={0.3}
              metalness={0.25}
            />
          </mesh>
        </group>
      )}

      {ftype === "hospital" && (
        <group>
          {/* Main clinical tower */}
          <mesh position={[-0.12, 0.78, 0]}>
            <boxGeometry args={[0.78, 1.56, 0.68]} />
            <meshStandardMaterial
              color={baseColor}
              roughness={0.35}
              metalness={0.12}
            />
          </mesh>
          {/* Lateral wing */}
          <mesh position={[0.36, 0.38, 0.08]}>
            <boxGeometry args={[0.48, 0.76, 0.56]} />
            <meshStandardMaterial
              color={baseColor}
              roughness={0.4}
              metalness={0.1}
            />
          </mesh>
          {/* Roof crown */}
          <mesh position={[-0.12, 1.6, 0]}>
            <cylinderGeometry args={[0.24, 0.24, 0.06, 20]} />
            <meshStandardMaterial color="#FAF8F3" roughness={0.3} />
          </mesh>
        </group>
      )}

      {ftype === "chc" && (
        <group>
          {/* L-shaped clinic pavilion */}
          <mesh position={[-0.1, 0.32, -0.1]}>
            <boxGeometry args={[0.8, 0.64, 0.36]} />
            <meshStandardMaterial color={baseColor} roughness={0.45} />
          </mesh>
          <mesh position={[0.16, 0.26, 0.18]}>
            <boxGeometry args={[0.36, 0.52, 0.52]} />
            <meshStandardMaterial color={baseColor} roughness={0.45} />
          </mesh>
        </group>
      )}

      {ftype === "phc" && (
        <group>
          {/* Compact primary health post with sloped roof cap */}
          <mesh position={[0, 0.22, 0]}>
            <boxGeometry args={[0.56, 0.44, 0.56]} />
            <meshStandardMaterial color={baseColor} roughness={0.5} />
          </mesh>
          <mesh position={[0, 0.52, 0]} rotation={[0, Math.PI / 4, 0]}>
            <coneGeometry args={[0.42, 0.24, 4]} />
            <meshStandardMaterial color="#FAF8F3" roughness={0.4} />
          </mesh>
        </group>
      )}

      {(selected || hovered) && (
        <Text
          position={[0, ftype === "hospital" ? 2.05 : 1.25, 0]}
          fontSize={0.32}
          color="#FAF8F3"
          anchorX="center"
          anchorY="bottom"
          outlineWidth={0.03}
          outlineColor="#191B19"
        >
          {node.facility.facility_id}
        </Text>
      )}
    </group>
  );
}

function AnimatedRoutesLayer({
  routes,
  nodeMap,
  animate,
}: {
  routes: TransportationRouteRecord[];
  nodeMap: Map<string, FacilityNodeMeta>;
  animate: boolean;
}) {
  const pulseRef = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);

  const routeSegments = useMemo(() => {
    const out: Array<{
      start: THREE.Vector3;
      end: THREE.Vector3;
      cold: boolean;
      phase: number;
    }> = [];
    routes.forEach((r, idx) => {
      const o = nodeMap.get(r.origin_facility_id);
      const d = nodeMap.get(r.destination_facility_id);
      if (!o || !d) return;
      out.push({
        start: new THREE.Vector3(o.pos[0], 0.25, o.pos[2]),
        end: new THREE.Vector3(d.pos[0], 0.25, d.pos[2]),
        cold: r.cold_chain_compatible,
        phase: (idx * 0.137) % 1,
      });
    });
    return out;
  }, [routes, nodeMap]);

  const lineGeometry = useMemo(() => {
    const positions: number[] = [];
    const colors: number[] = [];
    const coldCol = new THREE.Color("#E7B85C");
    const normCol = new THREE.Color("#5A6A62");
    for (const seg of routeSegments) {
      positions.push(
        seg.start.x,
        seg.start.y,
        seg.start.z,
        seg.end.x,
        seg.end.y,
        seg.end.z,
      );
      const c = seg.cold ? coldCol : normCol;
      colors.push(c.r, c.g, c.b, c.r, c.g, c.b);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute(
      "position",
      new THREE.Float32BufferAttribute(positions, 3),
    );
    geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    return geo;
  }, [routeSegments]);

  useFrame((state) => {
    const mesh = pulseRef.current;
    if (!mesh || routeSegments.length === 0) return;
    const tBase = animate ? state.clock.getElapsedTime() * 0.22 : 0.35;
    for (let i = 0; i < routeSegments.length; i += 1) {
      const seg = routeSegments[i];
      const alpha = (tBase + seg.phase) % 1;
      const arcY = Math.sin(alpha * Math.PI) * 0.45;
      dummy.position.lerpVectors(seg.start, seg.end, alpha);
      dummy.position.y += arcY;
      dummy.scale.setScalar(seg.cold ? 0.11 : 0.08);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  });

  if (routeSegments.length === 0) return null;

  return (
    <group>
      <lineSegments geometry={lineGeometry}>
        <lineBasicMaterial vertexColors transparent opacity={0.42} />
      </lineSegments>
      <instancedMesh
        ref={pulseRef}
        args={[undefined, undefined, routeSegments.length]}
      >
        <sphereGeometry args={[1, 10, 10]} />
        <meshBasicMaterial color="#E7B85C" />
      </instancedMesh>
    </group>
  );
}

export function DigitalTwin3D({
  nodes,
  routes,
  selectedFacilityId,
  onSelectFacility,
  animateRoutes,
}: {
  nodes: FacilityNodeMeta[];
  routes: TransportationRouteRecord[];
  selectedFacilityId: string | null;
  onSelectFacility: (id: string) => void;
  animateRoutes: boolean;
}) {
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  const nodeMap = useMemo(() => {
    const m = new Map<string, FacilityNodeMeta>();
    nodes.forEach((n) => m.set(n.facility.facility_id, n));
    return m;
  }, [nodes]);

  const activeAnim = animateRoutes && !reducedMotion;

  return (
    <div
      style={{
        width: "100%",
        height: "580px",
        background: "#191B19",
        border: "1px solid var(--border-dark)",
        borderRadius: "2px",
        position: "relative",
      }}
    >
      <Canvas
        dpr={[1, 1.5]}
        camera={{ position: [0, 17, 19], fov: 42 }}
        frameloop={activeAnim ? "always" : "demand"}
        onPointerMissed={() => onSelectFacility("")}
      >
        <color attach="background" args={["#191B19"]} />
        <ambientLight intensity={0.7} />
        <directionalLight
          position={[12, 22, 10]}
          intensity={1.45}
          color="#FAF8F3"
        />
        <directionalLight
          position={[-10, 8, -12]}
          intensity={0.5}
          color="#E7B85C"
        />

        {/* Architectural coordinate grid */}
        <gridHelper
          args={[32, 32, "#343834", "#252825"]}
          position={[0, 0, 0]}
        />

        <AnimatedRoutesLayer
          routes={routes}
          nodeMap={nodeMap}
          animate={activeAnim}
        />

        {nodes.map((node) => (
          <FacilityBuilding
            key={node.facility.facility_id}
            node={node}
            selected={selectedFacilityId === node.facility.facility_id}
            onSelect={onSelectFacility}
          />
        ))}

        <OrbitControls
          enableDamping
          dampingFactor={0.08}
          minDistance={6}
          maxDistance={38}
          maxPolarAngle={Math.PI / 2.15}
        />
      </Canvas>
    </div>
  );
}
