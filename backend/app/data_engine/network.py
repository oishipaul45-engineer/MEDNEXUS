"""Deterministic transportation network generator across the 25 simulated Kolkata facilities."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.data_engine.catalogs import FACILITIES_CATALOG


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def build_transportation_network(rng: np.random.Generator) -> list[dict[str, Any]]:
    """Build directed intra-Kolkata transfer corridors among warehouses, hospitals, CHCs, and PHCs."""
    facilities = list(FACILITIES_CATALOG)
    by_type = {
        "warehouse": [f for f in facilities if f["facility_type"] == "warehouse"],
        "hospital": [f for f in facilities if f["facility_type"] == "hospital"],
        "chc": [f for f in facilities if f["facility_type"] == "chc"],
        "phc": [f for f in facilities if f["facility_type"] == "phc"],
    }

    pairs: set[tuple[str, str]] = set()

    # 1. Bidirectional corridors between all 3 warehouses
    for w1 in by_type["warehouse"]:
        for w2 in by_type["warehouse"]:
            if w1["facility_id"] != w2["facility_id"]:
                pairs.add((w1["facility_id"], w2["facility_id"]))

    # 2. Warehouses -> all clinical facilities (and reverse return corridors to central warehouses)
    for w in by_type["warehouse"]:
        for f in by_type["hospital"] + by_type["chc"] + by_type["phc"]:
            pairs.add((w["facility_id"], f["facility_id"]))
            if f["facility_type"] == "hospital":
                pairs.add((f["facility_id"], w["facility_id"]))

    # 3. Hospitals <-> Hospitals within 10 km or same zone (mutual aid)
    for h1 in by_type["hospital"]:
        for h2 in by_type["hospital"]:
            if h1["facility_id"] == h2["facility_id"]:
                continue
            d = haversine_km(h1["latitude"], h1["longitude"], h2["latitude"], h2["longitude"])
            if d <= 9.0 or h1["zone"] == h2["zone"]:
                pairs.add((h1["facility_id"], h2["facility_id"]))

    # 4. Hospitals <-> nearby CHCs/PHCs, and CHCs <-> nearby PHCs
    for h in by_type["hospital"]:
        for c in by_type["chc"]:
            d = haversine_km(h["latitude"], h["longitude"], c["latitude"], c["longitude"])
            if d <= 7.0 or h["zone"] == c["zone"]:
                pairs.add((h["facility_id"], c["facility_id"]))
                pairs.add((c["facility_id"], h["facility_id"]))

    for c in by_type["chc"]:
        for p in by_type["phc"]:
            d = haversine_km(c["latitude"], c["longitude"], p["latitude"], p["longitude"])
            if d <= 6.5 or c["zone"] == p["zone"]:
                pairs.add((c["facility_id"], p["facility_id"]))
                pairs.add((p["facility_id"], c["facility_id"]))

    fac_map = {f["facility_id"]: f for f in facilities}
    routes: list[dict[str, Any]] = []

    for idx, (orig_id, dest_id) in enumerate(sorted(pairs), start=1):
        orig = fac_map[orig_id]
        dest = fac_map[dest_id]
        straight_km = haversine_km(
            orig["latitude"], orig["longitude"], dest["latitude"], dest["longitude"]
        )
        road_factor = float(rng.uniform(1.28, 1.48))
        distance_km = round(max(1.2, straight_km * road_factor), 2)

        # Kolkata urban speed ~16-26 km/h depending on congestion + loading buffer
        avg_speed_kmh = float(rng.uniform(16.0, 25.0))
        travel_time_minutes = max(12, int(round((distance_km / avg_speed_kmh) * 60.0 + 10.0)))

        cold_chain_compatible = int(
            orig["cold_chain_capable"] == 1
            and dest["cold_chain_capable"] == 1
            and (orig["facility_type"] == "warehouse" or rng.random() < 0.85)
        )

        # ~95% baseline route availability; warehouse corridors always initially available
        is_available = int(
            orig["facility_type"] == "warehouse" or rng.random() < 0.94
        )

        base_unit_cost = 0.35 + 0.08 * distance_km + (0.25 if cold_chain_compatible else 0.0)
        transport_cost_per_unit = round(base_unit_cost, 2)
        fixed_dispatch_cost = round(250.0 + 28.0 * distance_km + (180.0 if cold_chain_compatible else 0.0), 2)

        if orig["facility_type"] == "warehouse":
            max_daily_capacity = int(rng.integers(4500, 12000))
        elif orig["facility_type"] == "hospital":
            max_daily_capacity = int(rng.integers(1200, 4000))
        else:
            max_daily_capacity = int(rng.integers(400, 1500))

        routes.append(
            {
                "route_id": f"RTE-{idx:04d}",
                "origin_facility_id": orig_id,
                "destination_facility_id": dest_id,
                "distance_km": distance_km,
                "travel_time_minutes": travel_time_minutes,
                "transport_cost_per_unit": transport_cost_per_unit,
                "fixed_dispatch_cost": fixed_dispatch_cost,
                "is_available": is_available,
                "cold_chain_compatible": cold_chain_compatible,
                "max_daily_capacity_units": max_daily_capacity,
            }
        )

    return routes
