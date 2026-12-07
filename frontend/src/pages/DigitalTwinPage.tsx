function projectToScene(lat: number, lon: number): [number, number, number] {
  return [(lon - 88.36) * 102 * 1.15, 0, -(lat - 22.55) * 111 * 1.15];
}

import { Box, Map as MapIcon, Search } from "lucide-react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { FacilityNodeMeta } from "../components/DigitalTwin3D";
import { DigitalTwinGeoMap } from "../components/DigitalTwinGeoMap";
import {
  PageHeader,
  RiskPill,
  StateFeedback,
  type AppRouteId,
} from "../components/EditorialPrimitives";
import { apiClient } from "../services/apiClient";
import type {
  FacilityRecord,
  InventoryBatchRecord,
  MedicineRecord,
  RiskItemRecord,
  TransportationRouteRecord,
} from "../types/api";

const DigitalTwin3D = lazy(() =>
  import("../components/DigitalTwin3D").then((m) => ({
    default: m.DigitalTwin3D,
  })),
);

async function loadAllNetworkRisks(signal: AbortSignal) {
  const items: RiskItemRecord[] = [];
  let offset = 0;
  while (true) {
    const page = await apiClient.getNetworkRisk(
      {
        horizon_days: 14,
        limit: 500,
        offset,
      },
      signal,
    );
    items.push(...page.items);
    offset += page.items.length;
    if (offset >= page.total) break;
    if (!page.items.length) {
      throw new Error("Incomplete network risk coverage");
    }
  }
  return items;
}

export function DigitalTwinPage({
  onInspectForecast,
}: {
  onInspectForecast: (facilityId: string, medicineId: string) => void;
  onNavigate?: (route: AppRouteId) => void;
}) {
  const [facilities, setFacilities] = useState<FacilityRecord[]>([]);
  const [medicines, setMedicines] = useState<MedicineRecord[]>([]);
  const [routes, setRoutes] = useState<TransportationRouteRecord[]>([]);
  const [networkRisks, setNetworkRisks] = useState<RiskItemRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [riskStatus, setRiskStatus] = useState(
    "Loading risk overlays in background...",
  );
  const [error, setError] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<"3d" | "geo">("geo");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [routeFilter, setRouteFilter] = useState<
    "all" | "available" | "cold_chain" | "selected_only"
  >("available");
  const [selectedMedicineId, setSelectedMedicineId] = useState<string>("ALL");
  const [animateRoutes, setAnimateRoutes] = useState(true);
  const [selectedFacilityId, setSelectedFacilityId] =
    useState<string>("FAC-HSP-01");

  const [facilityInventory, setFacilityInventory] = useState<
    InventoryBatchRecord[]
  >([]);
  const [facilityRiskItems, setFacilityRiskItems] = useState<RiskItemRecord[]>(
    [],
  );
  const [inspectorLoading, setInspectorLoading] = useState(false);

  useEffect(() => {
    const ctrl = new AbortController();
    setLoading(true);
    Promise.all([
      apiClient.getFacilities(50, 0, ctrl.signal),
      apiClient.getMedicines(100, 0, ctrl.signal),
      apiClient.getTransportationRoutes(500, 0, ctrl.signal),
    ])
      .then(([facRes, medRes, rteRes]) => {
        setFacilities(facRes.items);
        setMedicines(medRes.items);
        setRoutes(rteRes.items);

        setError(null);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load digital twin network.",
        );
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    if (!selectedFacilityId) return;
    const ctrl = new AbortController();
    setInspectorLoading(true);
    Promise.all([
      apiClient.getInventoryBatches(
        { facility_id: selectedFacilityId, status: "active", limit: 25 },
        ctrl.signal,
      ),
      apiClient.getFacilityRisk(selectedFacilityId, 14, 10, ctrl.signal),
    ])
      .then(([invRes, riskRes]) => {
        setFacilityInventory(invRes.items);
        setFacilityRiskItems(riskRes.items);
      })
      .catch(() => {
        // handled cleanly by empty inspector fallback
      })
      .finally(() => setInspectorLoading(false));
    return () => ctrl.abort();
  }, [selectedFacilityId]);

  useEffect(() => {
    if (loading || error) return;

    const ctrl = new AbortController();

    loadAllNetworkRisks(ctrl.signal)
      .then((items) => {
        if (!ctrl.signal.aborted) {
          setNetworkRisks(items);
          setRiskStatus("");
        }
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setRiskStatus(
            "Risk overlays unavailable. Facility locations remain available.",
          );
        }
      });

    return () => ctrl.abort();
  }, [loading, error]);
  const nodes: FacilityNodeMeta[] = useMemo(() => {
    const riskMap = new Map<
      string,
      {
        score: number;
        tier: "critical" | "high" | "moderate" | "low";
        prob: number;
      }
    >();
    for (const r of networkRisks) {
      if (selectedMedicineId !== "ALL" && r.medicine_id !== selectedMedicineId)
        continue;
      const prev = riskMap.get(r.facility_id);
      if (!prev || r.risk_score > prev.score) {
        riskMap.set(r.facility_id, {
          score: r.risk_score,
          tier: r.risk_tier,
          prob: r.probability_of_stockout,
        });
      }
    }

    const q = search.trim().toLowerCase();
    return facilities
      .filter((f) =>
        typeFilter === "all" ? true : f.facility_type === typeFilter,
      )
      .filter((f) =>
        !q
          ? true
          : f.name.toLowerCase().includes(q) ||
            f.facility_id.toLowerCase().includes(q) ||
            f.zone.toLowerCase().includes(q),
      )
      .map((f) => {
        const rm = riskMap.get(f.facility_id);
        return {
          facility: f,
          pos: projectToScene(f.latitude, f.longitude),
          riskScore: rm?.score ?? 0,
          riskTier: rm?.tier ?? "low",
          stockoutProb: rm?.prob ?? 0,
        };
      });
  }, [facilities, networkRisks, selectedMedicineId, search, typeFilter]);

  const filteredRoutes = useMemo(() => {
    const visibleIds = new Set(nodes.map((n) => n.facility.facility_id));
    return routes.filter((r) => {
      if (
        !visibleIds.has(r.origin_facility_id) ||
        !visibleIds.has(r.destination_facility_id)
      )
        return false;
      if (routeFilter === "available" && !r.is_available) return false;
      if (
        routeFilter === "cold_chain" &&
        (!r.is_available || !r.cold_chain_compatible)
      )
        return false;
      if (routeFilter === "selected_only") {
        if (!selectedFacilityId) return false;
        return (
          r.origin_facility_id === selectedFacilityId ||
          r.destination_facility_id === selectedFacilityId
        );
      }
      return true;
    });
  }, [routes, nodes, routeFilter, selectedFacilityId]);

  const selectedFacility =
    facilities.find((f) => f.facility_id === selectedFacilityId) ?? null;

  return (
    <div className="page-shell">
      <PageHeader
        indexCode="01"
        eyebrow="INTERACTIVE HEALTHCARE DIGITAL TWIN"
        title="Kolkata Supply Network"
        serifAccent="in 3D"
        lead="All 25 simulated facilities rendered at their WGS84 coordinates with distinct architectural forms (warehouses, hospitals, CHCs, PHCs), live computed risk overlays, and animated transit corridors."
        rightSlot={
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <button
              type="button"
              className={viewMode === "3d" ? "btn-primary" : "btn-ghost"}
              onClick={() => setViewMode("3d")}
            >
              <Box size={14} /> 3D Twin
            </button>
            <button
              type="button"
              className={viewMode === "geo" ? "btn-primary" : "btn-ghost"}
              onClick={() => setViewMode("geo")}
            >
              <MapIcon size={14} /> Geo Map
            </button>
          </div>
        }
      />

      <StateFeedback loading={loading} error={error} />

      {!loading && !error && riskStatus && (
        <div
          className="panel"
          role="status"
          style={{ marginBottom: "1rem", padding: "0.8rem" }}
        >
          {riskStatus} Risk colours are provisional, not confirmed low-risk
          classifications.
        </div>
      )}

      {!loading && !error && (
        <>
          {/* Filter Toolbar */}
          <div
            className="panel"
            style={{
              marginBottom: "1.25rem",
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
              gap: "0.85rem",
              alignItems: "end",
            }}
          >
            <div>
              <label className="ed-label" htmlFor="twin-search">
                Search Facility / Zone
              </label>
              <div style={{ position: "relative" }}>
                <Search
                  size={14}
                  style={{
                    position: "absolute",
                    left: "0.6rem",
                    top: "0.62rem",
                    color: "var(--ink-muted)",
                  }}
                />
                <input
                  id="twin-search"
                  className="ed-input"
                  style={{ width: "100%", paddingLeft: "1.9rem" }}
                  placeholder="FAC-HSP, Salt Lake..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="ed-label" htmlFor="twin-type">
                Facility Tier
              </label>
              <select
                id="twin-type"
                className="ed-select"
                style={{ width: "100%" }}
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
              >
                <option value="all">All Tiers (25)</option>
                <option value="warehouse">Warehouses (3)</option>
                <option value="hospital">Hospitals (8)</option>
                <option value="chc">CHCs (7)</option>
                <option value="phc">PHCs (7)</option>
              </select>
            </div>

            <div>
              <label className="ed-label" htmlFor="twin-med">
                Risk Overlay Medicine
              </label>
              <select
                id="twin-med"
                className="ed-select"
                style={{ width: "100%" }}
                value={selectedMedicineId}
                onChange={(e) => setSelectedMedicineId(e.target.value)}
              >
                <option value="ALL">Peak Facility Risk (All Medicines)</option>
                {medicines.map((m) => (
                  <option key={m.medicine_id} value={m.medicine_id}>
                    {m.medicine_id} / {m.generic_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="ed-label" htmlFor="twin-routes">
                Transportation Corridors
              </label>
              <select
                id="twin-routes"
                className="ed-select"
                style={{ width: "100%" }}
                value={routeFilter}
                onChange={(e) =>
                  setRouteFilter(e.target.value as typeof routeFilter)
                }
              >
                <option value="available">Available Routes</option>
                <option value="cold_chain">Cold-Chain Certified Only</option>
                <option value="selected_only">Selected Facility Only</option>
                <option value="all">All Routes ({routes.length})</option>
              </select>
            </div>

            <div
              style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}
            >
              <button
                type="button"
                className="btn-ghost"
                style={{ width: "100%", justifyContent: "center" }}
                onClick={() => setAnimateRoutes((v) => !v)}
              >
                {animateRoutes ? "Pause Pulses" : "Animate Pulses"}
              </button>
            </div>
          </div>

          {/* Main Stage + Inspector */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "minmax(0, 1fr) 390px",
              gap: "1.25rem",
              alignItems: "start",
            }}
          >
            <div>
              {viewMode === "3d" ? (
                <Suspense
                  fallback={
                    <div
                      className="panel-carbon"
                      style={{
                        height: "580px",
                        display: "grid",
                        placeItems: "center",
                      }}
                    >
                      <span
                        className="mono-tag"
                        style={{ color: "var(--ink-light-muted)" }}
                      >
                        LOADING 3D NETWORK SCENE...
                      </span>
                    </div>
                  }
                >
                  <DigitalTwin3D
                    nodes={nodes}
                    routes={filteredRoutes}
                    selectedFacilityId={selectedFacilityId}
                    onSelectFacility={(id) => setSelectedFacilityId(id)}
                    animateRoutes={animateRoutes}
                  />
                </Suspense>
              ) : (
                <DigitalTwinGeoMap
                  nodes={nodes}
                  routes={filteredRoutes}
                  selectedFacilityId={selectedFacilityId}
                  onSelectFacility={(id) => setSelectedFacilityId(id)}
                />
              )}

              {/* Legend */}
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "1.2rem",
                  marginTop: "0.75rem",
                  fontSize: "0.78rem",
                  color: "var(--ink-muted)",
                }}
              >
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "0.35rem",
                  }}
                >
                  <span
                    style={{
                      width: 10,
                      height: 10,
                      background: "var(--vermilion)",
                      display: "inline-block",
                    }}
                  />{" "}
                  Critical Risk
                </span>
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "0.35rem",
                  }}
                >
                  <span
                    style={{
                      width: 10,
                      height: 10,
                      background: "var(--amber)",
                      display: "inline-block",
                    }}
                  />{" "}
                  High / Moderate Risk
                </span>
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "0.35rem",
                  }}
                >
                  <span
                    style={{
                      width: 10,
                      height: 10,
                      background: "var(--surgical)",
                      display: "inline-block",
                    }}
                  />{" "}
                  Low Risk / Covered
                </span>
                <span className="mono-tag">
                  VISIBLE: {nodes.length} FACILITIES / {filteredRoutes.length}{" "}
                  ROUTES / DRAG TO ROTATE / SCROLL TO ZOOM
                </span>
              </div>
            </div>

            {/* Facility Inspector Drawer */}
            <aside className="panel" aria-label="Selected facility inspector">
              {!selectedFacility ? (
                <div style={{ padding: "1rem 0" }}>
                  <div className="mono-tag">FACILITY INSPECTOR</div>
                  <p style={{ color: "var(--ink-muted)", marginTop: "0.5rem" }}>
                    Click any architectural node in the 3D network or
                    geographical map to inspect live inventory batches and
                    14-day stockout risk predictions.
                  </p>
                </div>
              ) : (
                <div>
                  <div
                    className="mono-tag"
                    style={{ color: "var(--vermilion)" }}
                  >
                    {selectedFacility.facility_id} /{" "}
                    {selectedFacility.facility_type.toUpperCase()}
                  </div>
                  <h2
                    style={{
                      margin: "0.35rem 0 0.4rem",
                      fontSize: "1.2rem",
                      lineHeight: 1.25,
                    }}
                  >
                    {selectedFacility.name}
                  </h2>
                  <div className="mono-tag" style={{ marginBottom: "0.9rem" }}>
                    {selectedFacility.zone} /{" "}
                    {selectedFacility.latitude.toFixed(4)} / N,{" "}
                    {selectedFacility.longitude.toFixed(4)} / E
                  </div>

                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "1fr 1fr",
                      gap: "0.65rem",
                      padding: "0.75rem",
                      background: "var(--porcelain)",
                      border: "1px solid var(--border-dark)",
                      marginBottom: "1rem",
                      fontSize: "0.8rem",
                    }}
                  >
                    <div>
                      <span className="mono-tag">BEDS</span>
                      <div className="mono-value" style={{ fontWeight: 600 }}>
                        {selectedFacility.bed_capacity}
                      </div>
                    </div>
                    <div>
                      <span className="mono-tag">THROUGHPUT/DAY</span>
                      <div className="mono-value" style={{ fontWeight: 600 }}>
                        {selectedFacility.daily_patient_throughput}
                      </div>
                    </div>
                    <div>
                      <span className="mono-tag">COLD CHAIN</span>
                      <div className="mono-value" style={{ fontWeight: 600 }}>
                        {selectedFacility.cold_chain_capable
                          ? "2-8\u00B0C Capable"
                          : "Ambient Only"}
                      </div>
                    </div>
                    <div>
                      <span className="mono-tag">ACTIVE BATCHES</span>
                      <div className="mono-value" style={{ fontWeight: 600 }}>
                        {facilityInventory.length}+
                      </div>
                    </div>
                  </div>

                  <div className="mono-tag" style={{ marginBottom: "0.5rem" }}>
                    TOP 14-DAY SHORTAGE RISKS AT FACILITY
                  </div>
                  {inspectorLoading ? (
                    <p className="mono-tag">Loading facility predictions...</p>
                  ) : facilityRiskItems.length === 0 ? (
                    <p
                      style={{ fontSize: "0.84rem", color: "var(--ink-muted)" }}
                    >
                      No risk predictions available.
                    </p>
                  ) : (
                    <div style={{ display: "grid", gap: "0.55rem" }}>
                      {facilityRiskItems.slice(0, 6).map((item) => (
                        <div
                          key={item.medicine_id}
                          style={{
                            padding: "0.6rem 0.7rem",
                            border: "1px solid var(--border-dark)",
                            background: "#fff",
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: "0.5rem",
                          }}
                        >
                          <div style={{ minWidth: 0 }}>
                            <div
                              style={{
                                fontWeight: 600,
                                fontSize: "0.84rem",
                                whiteSpace: "nowrap",
                                overflow: "hidden",
                                textOverflow: "ellipsis",
                              }}
                            >
                              {item.generic_name}
                            </div>
                            <div
                              className="mono-tag"
                              style={{ fontSize: "0.66rem" }}
                            >
                              AVAIL {item.current_available_inventory} / PROB{" "}
                              {(item.probability_of_stockout * 100).toFixed(0)}%
                              / SCORE {item.risk_score}
                            </div>
                          </div>
                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: "0.4rem",
                            }}
                          >
                            <RiskPill tier={item.risk_tier} />
                            <button
                              type="button"
                              className="btn-ghost"
                              style={{
                                padding: "0.25rem 0.5rem",
                                fontSize: "0.7rem",
                              }}
                              onClick={() =>
                                onInspectForecast(
                                  selectedFacility.facility_id,
                                  item.medicine_id,
                                )
                              }
                            >
                              Forecast
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
