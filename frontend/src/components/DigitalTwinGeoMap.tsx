import type { FacilityNodeMeta } from "./DigitalTwin3D";
import type { TransportationRouteRecord } from "../types/api";

const RISK_FILL: Record<"critical" | "high" | "moderate" | "low", string> = {
  critical: "#E94328",
  high: "#E7B85C",
  moderate: "#D4A84F",
  low: "#315B4C",
};

export function DigitalTwinGeoMap({
  nodes,
  routes,
  selectedFacilityId,
  onSelectFacility,
}: {
  nodes: FacilityNodeMeta[];
  routes: TransportationRouteRecord[];
  selectedFacilityId: string | null;
  onSelectFacility: (id: string) => void;
}) {
  const width = 920;
  const height = 560;
  const pad = 48;

  const lats = nodes.map((n) => n.facility.latitude);
  const lons = nodes.map((n) => n.facility.longitude);
  const minLat = Math.min(...lats, 22.45);
  const maxLat = Math.max(...lats, 22.64);
  const minLon = Math.min(...lons, 88.27);
  const maxLon = Math.max(...lons, 88.45);

  const toXY = (lat: number, lon: number): [number, number] => {
    const x =
      pad +
      ((lon - minLon) / Math.max(1e-6, maxLon - minLon)) * (width - 2 * pad);
    const y =
      height -
      pad -
      ((lat - minLat) / Math.max(1e-6, maxLat - minLat)) * (height - 2 * pad);
    return [x, y];
  };

  const coordMap = new Map<string, [number, number]>();
  nodes.forEach((n) =>
    coordMap.set(
      n.facility.facility_id,
      toXY(n.facility.latitude, n.facility.longitude),
    ),
  );

  return (
    <div
      style={{
        width: "100%",
        height: "580px",
        background: "#FAF8F3",
        border: "1px solid var(--border-dark)",
        borderRadius: "2px",
        overflow: "hidden",
        position: "relative",
      }}
    >
      <svg
        viewBox={`0 0 ${width} ${height}`}
        style={{ width: "100%", height: "100%" }}
        role="img"
        aria-label="Kolkata simulated facilities geographic projection"
      >
        {/* Subtle coordinate graticule */}
        {[0.2, 0.4, 0.6, 0.8].map((t) => (
          <g key={t}>
            <line
              x1={pad}
              y1={pad + t * (height - 2 * pad)}
              x2={width - pad}
              y2={pad + t * (height - 2 * pad)}
              stroke="rgba(25,27,25,0.08)"
              strokeDasharray="3 4"
            />
            <line
              x1={pad + t * (width - 2 * pad)}
              y1={pad}
              x2={pad + t * (width - 2 * pad)}
              y2={height - pad}
              stroke="rgba(25,27,25,0.08)"
              strokeDasharray="3 4"
            />
          </g>
        ))}

        <defs>
          <radialGradient id="critical-zone">
            <stop offset="0%" stopColor="#D71920" stopOpacity=".72" />
            <stop offset="45%" stopColor="#F04438" stopOpacity=".42" />
            <stop offset="100%" stopColor="#F04438" stopOpacity="0" />
          </radialGradient>

          <radialGradient id="high-zone">
            <stop offset="0%" stopColor="#F47721" stopOpacity=".65" />
            <stop offset="100%" stopColor="#F47721" stopOpacity="0" />
          </radialGradient>

          <radialGradient id="moderate-zone">
            <stop offset="0%" stopColor="#E7B85C" stopOpacity=".45" />
            <stop offset="100%" stopColor="#E7B85C" stopOpacity="0" />
          </radialGradient>
        </defs>

        <g pointerEvents="none">
          {nodes
            .filter((n) => n.riskTier !== "low")
            .map((n) => {
              const point = coordMap.get(n.facility.facility_id);
              if (!point) return null;

              const radius =
                n.riskTier === "critical"
                  ? 78
                  : n.riskTier === "high"
                    ? 58
                    : 40;

              return (
                <circle
                  key={"zone-" + n.facility.facility_id}
                  cx={point[0]}
                  cy={point[1]}
                  r={radius}
                  fill={"url(#" + n.riskTier + "-zone)"}
                >
                  <animate
                    attributeName="opacity"
                    values=".65;1;.65"
                    dur="5s"
                    repeatCount="indefinite"
                  />
                </circle>
              );
            })}
        </g>
        {/* Transportation routes */}
        {routes.map((r) => {
          const p1 = coordMap.get(r.origin_facility_id);
          const p2 = coordMap.get(r.destination_facility_id);
          if (!p1 || !p2) return null;
          return (
            <line
              key={r.route_id}
              x1={p1[0]}
              y1={p1[1]}
              x2={p2[0]}
              y2={p2[1]}
              stroke={
                r.cold_chain_compatible
                  ? "rgba(49, 91, 76, 0.32)"
                  : "rgba(25, 27, 25, 0.14)"
              }
              strokeWidth={r.cold_chain_compatible ? 1.4 : 0.9}
            />
          );
        })}

        {/* 25 Kolkata Facilities */}
        {nodes.map((n) => {
          const [cx, cy] = coordMap.get(n.facility.facility_id) ?? [0, 0];
          const isSel = n.facility.facility_id === selectedFacilityId;
          const fill = RISK_FILL[n.riskTier];
          const r =
            n.facility.facility_type === "warehouse"
              ? 10
              : n.facility.facility_type === "hospital"
                ? 8
                : n.facility.facility_type === "chc"
                  ? 6
                  : 5;

          return (
            <g
              key={n.facility.facility_id}
              transform={`translate(${cx}, ${cy})`}
              style={{ cursor: "pointer" }}
              onClick={() => onSelectFacility(n.facility.facility_id)}
            >
              {isSel && (
                <circle
                  r={r + 6}
                  fill="none"
                  stroke="#191B19"
                  strokeWidth={2}
                />
              )}
              {n.facility.facility_type === "warehouse" ? (
                <rect
                  x={-r}
                  y={-r}
                  width={r * 2}
                  height={r * 2}
                  fill={fill}
                  stroke="#191B19"
                  strokeWidth={1.2}
                />
              ) : (
                <circle r={r} fill={fill} stroke="#191B19" strokeWidth={1.2} />
              )}
              <text
                x={r + 5}
                y={3}
                fontSize="10"
                fontFamily="IBM Plex Mono, monospace"
                fill="#191B19"
                fontWeight={isSel ? 700 : 500}
              >
                {n.facility.facility_id.replace("FAC-", "")}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
