import csv
import math
from typing import Any, Dict, List, Tuple

from config import DEMAND_PATH


def haversine_m(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    radius = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def load_demand_grid() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with DEMAND_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append({
                "grid_id": row["grid_id"],
                "district": row["district"],
                "lng": float(row["lng"]),
                "lat": float(row["lat"]),
                "demand": float(row["demand"]),
            })
    return rows


def _has_coord(site: Dict[str, Any]) -> bool:
    return bool(str(site.get("lng", "")).strip() and str(site.get("lat", "")).strip())


def nearest_site(lng: float, lat: float, sites: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], float]:
    sites = [s for s in sites if _has_coord(s)]
    if not sites:
        return {}, float("inf")
    best: Dict[str, Any] = {}
    best_dist = float("inf")
    for site in sites:
        dist = haversine_m(lng, lat, float(site["lng"]), float(site["lat"]))
        if dist < best_dist:
            best_dist = dist
            best = site
    return best, best_dist


def cluster_points(points: List[Dict[str, Any]], max_dist: float = 5000.0) -> List[Dict[str, Any]]:
    clusters: List[Dict[str, Any]] = []
    for point in points:
        placed = False
        for cluster in clusters:
            dist = haversine_m(point["lng"], point["lat"], cluster["center_lng"], cluster["center_lat"])
            if dist <= max_dist:
                cluster["points"].append(point)
                cluster["grid_ids"].append(point["grid_id"])
                cluster["districts"].add(point["district"])
                cluster["demand"] += point["demand"]
                n = len(cluster["points"])
                cluster["center_lng"] = sum(x["lng"] for x in cluster["points"]) / n
                cluster["center_lat"] = sum(x["lat"] for x in cluster["points"]) / n
                placed = True
                break
        if not placed:
            clusters.append({
                "cluster_id": f"BS-{len(clusters) + 1:02d}",
                "center_lng": point["lng"],
                "center_lat": point["lat"],
                "points": [point],
                "grid_ids": [point["grid_id"]],
                "districts": {point["district"]},
                "demand": point["demand"],
            })
    return clusters


def find_blind_spots(approved: List[Dict[str, Any]], radius_m: float, demand_threshold: float = 50.0) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    demand = load_demand_grid()
    uncovered: List[Dict[str, Any]] = []
    for grid in demand:
        _, dist = nearest_site(grid["lng"], grid["lat"], approved)
        grid["nearest_distance_m"] = round(dist, 1)
        if dist > radius_m and grid["demand"] >= demand_threshold:
            uncovered.append(grid)

    clusters = cluster_points(uncovered)
    summary = [{
        "cluster_id": c["cluster_id"],
        "center_lng": round(c["center_lng"], 5),
        "center_lat": round(c["center_lat"], 5),
        "district": "、".join(sorted(c["districts"])),
        "grid_count": len(c["points"]),
        "demand": round(c["demand"], 1),
        "grid_ids": ";".join(c["grid_ids"]),
    } for c in clusters]
    return uncovered, summary
