import csv
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from amap_client import geocode, place_text

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
HUBS_PATH = DATA_DIR / "hubs_public.csv"
CANDIDATES_PATH = DATA_DIR / "candidates.csv"
POI_POOL_PATH = OUTPUT_DIR / "poi_candidates.csv"
POOL_PATH = OUTPUT_DIR / "candidate_pool.csv"
CITY = os.getenv("AMAP_CITY", "深圳")

POI_KEYWORDS = ["物流园", "物流中心", "配送中心", "快递网点", "快递公司", "仓储中心"]
POI_PER_KEYWORD = 15
POI_MAX = 40
NEAR_TOL = 0.0005

SAMPLE_POINTS = [
    {
        "candidate_id": "S01", "name": "示例-学校过近配送点", "district": "南山区",
        "address": "示例地址（演示硬否决场景）", "land_type": "商业服务业用地",
        "in_protected_area": "false", "school_dist_m": "120", "hospital_dist_m": "300",
        "residential_dist_m": "160", "road_dist_m": "40", "service_radius_m": "3000",
        "demand_score": "85", "access_score": "90", "land_score": "80", "competition_score": "70",
        "source_type": "sample", "coordinate_source": "example", "source_url": "",
    },
    {
        "candidate_id": "S02", "name": "示例-生态敏感区配送点", "district": "宝安区",
        "address": "示例地址（演示硬否决场景）", "land_type": "工业用地",
        "in_protected_area": "true", "school_dist_m": "300", "hospital_dist_m": "320",
        "residential_dist_m": "180", "road_dist_m": "80", "service_radius_m": "3000",
        "demand_score": "70", "access_score": "75", "land_score": "72", "competition_score": "65",
        "source_type": "sample", "coordinate_source": "example", "source_url": "",
    },
    {
        "candidate_id": "S03", "name": "示例-禁入用地配送点", "district": "福田区",
        "address": "示例地址（演示硬否决场景）", "land_type": "居住用地",
        "in_protected_area": "false", "school_dist_m": "300", "hospital_dist_m": "310",
        "residential_dist_m": "150", "road_dist_m": "60", "service_radius_m": "3000",
        "demand_score": "70", "access_score": "76", "land_score": "68", "competition_score": "64",
        "source_type": "sample", "coordinate_source": "example", "source_url": "",
    },
]


def infer_land_type(hub_type: str, name: str) -> str:
    if hub_type == "货运枢纽":
        return "物流仓储用地"
    if "科技馆" in name:
        return "公共管理与服务设施用地"
    return "交通设施用地"


def resolve_coordinate(row: Dict[str, str]) -> Dict[str, Any]:
    geo = geocode(row["address"], CITY)
    if geo:
        return {"lng": geo["lng"], "lat": geo["lat"], "coordinate_source": "geocode", "district": geo["district"] or row["district"]}
    hits = place_text(row["name"], CITY, offset=1)
    if hits:
        hit = hits[0]
        return {"lng": hit["lng"], "lat": hit["lat"], "coordinate_source": "poi", "district": hit["district"] or row["district"]}
    return {"lng": "", "lat": "", "coordinate_source": "pending", "district": row["district"]}


def load_hubs() -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with HUBS_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["logistics_relevant"] == "yes":
                rows.append(row)
    return rows


def build_public_points() -> List[Dict[str, Any]]:
    points: List[Dict[str, Any]] = []
    for row in load_hubs():
        coord = resolve_coordinate(row)
        land_type = infer_land_type(row["hub_type"], row["name"])
        points.append({
            "candidate_id": row["hub_id"],
            "name": row["name"],
            "district": coord["district"],
            "address": row["address"],
            "lng": coord["lng"],
            "lat": coord["lat"],
            "land_type": land_type,
            "in_protected_area": "false",
            "school_dist_m": "",
            "hospital_dist_m": "",
            "residential_dist_m": "",
            "road_dist_m": "",
            "service_radius_m": "3000",
            "demand_score": "68",
            "access_score": "72",
            "land_score": "70",
            "competition_score": "66",
            "source_type": "public_hub",
            "coordinate_source": coord["coordinate_source"],
            "source_url": row["source_url"],
        })
    return points


def infer_poi_land(name: str) -> str:
    if any(k in name for k in ["快递", "配送", "物流", "仓储", "货运", "供应链", "快运", "电商", "速运", "前置仓", "转运", "分拨", "仓", "生鲜", "果蔬"]):
        return "物流仓储用地"
    if any(k in name for k in ["停车场", "公交", "车站", "场站", "车辆段", "码头"]):
        return "交通设施用地"
    return "商业服务业用地"


def _street_prefix(addresses: List[str]) -> str:
    for addr in addresses:
        m = re.match(r"^(.+?街道)", addr)
        if m:
            return m.group(1)
    return ""


def _clean_name(name: str) -> str:
    text = name
    for prefix in ["深圳市", "宝安区", "海洋新城"]:
        text = text.replace(prefix, "")
    return text.strip()


def fill_empty_address(item: Dict[str, Any], by_district: Dict[str, List[str]]) -> None:
    if item["address"]:
        item["address_note"] = ""
        return
    refs = by_district.get(item["district"], [])
    street = _street_prefix(refs)
    suffix = _clean_name(item["name"])
    if street and suffix:
        item["address"] = f"{street}{suffix}"
        item["address_note"] = "高德未返回门牌，地址按同园区邻近点位参照补全"
    else:
        item["address_note"] = "高德未维护详细门牌地址"


def _near(lng: float, lat: float, ref: Dict[str, Any]) -> bool:
    if not ref.get("lng") or not ref.get("lat"):
        return False
    return abs(lng - float(ref["lng"])) < NEAR_TOL and abs(lat - float(ref["lat"])) < NEAR_TOL


def collect_poi_pool(public_points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    pool: List[Dict[str, Any]] = []
    seen: set = set()
    refs = [{ "lng": p["lng"], "lat": p["lat"] } for p in public_points if p["lng"]]

    for keyword in POI_KEYWORDS:
        for hit in place_text(keyword, CITY, offset=POI_PER_KEYWORD):
            if len(pool) >= POI_MAX:
                break
            key = hit["id"] or f"{hit['name']}|{hit['address']}"
            if key in seen:
                continue
            if any(_near(hit["lng"], hit["lat"], ref) for ref in refs):
                continue
            seen.add(key)
            pool.append({
                "lng": hit["lng"],
                "lat": hit["lat"],
                "name": hit["name"],
                "district": hit["district"],
                "address": hit["address"],
                "land_type": infer_poi_land(hit["name"]),
            })
        if len(pool) >= POI_MAX:
            break

    by_district: Dict[str, List[str]] = {}
    for item in pool:
        by_district.setdefault(item["district"], []).append(item["address"])
    for item in pool:
        fill_empty_address(item, by_district)

    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(pool, start=1):
        note = "推断候选地块，非已建场站"
        if item.get("address_note"):
            note = f"{note}；{item['address_note']}"
        out.append({
            "candidate_id": f"P{idx:02d}",
            "name": item["name"],
            "district": item["district"],
            "address": item["address"],
            "lng": round(item["lng"], 6),
            "lat": round(item["lat"], 6),
            "land_type": item["land_type"],
            "source_type": "poi_candidate",
            "coordinate_source": "高德POI检索",
            "note": note,
        })
    return out


def poi_to_candidate(p: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "candidate_id": p["candidate_id"],
        "name": p["name"],
        "district": p["district"],
        "address": p["address"],
        "lng": p["lng"],
        "lat": p["lat"],
        "land_type": p["land_type"],
        "in_protected_area": "false",
        "school_dist_m": "",
        "hospital_dist_m": "",
        "residential_dist_m": "",
        "road_dist_m": "",
        "service_radius_m": "3000",
        "demand_score": "68",
        "access_score": "72",
        "land_score": "70",
        "competition_score": "66",
        "source_type": "poi_candidate",
        "coordinate_source": "poi",
        "source_url": "高德POI检索（推断候选地块，非已建场站）",
    }


def write_candidates(points: List[Dict[str, Any]]) -> None:
    fields = [
        "candidate_id", "name", "district", "address", "lng", "lat", "land_type",
        "in_protected_area", "school_dist_m", "hospital_dist_m", "residential_dist_m",
        "road_dist_m", "service_radius_m", "demand_score", "access_score",
        "land_score", "competition_score", "source_type", "coordinate_source", "source_url",
    ]
    with CANDIDATES_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(points)


def write_poi_pool(pool: List[Dict[str, Any]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = ["candidate_id", "name", "district", "address", "lng", "lat", "land_type", "source_type", "coordinate_source", "note"]
    with POI_POOL_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(pool)


def _coord_label(value: str) -> str:
    return {"geocode": "高德地理编码", "poi": "高德POI检索", "pending": "坐标待校对"}.get(value, value)


def write_pool(public_points: List[Dict[str, Any]], poi_pool: List[Dict[str, Any]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []
    for p in public_points:
        records.append({
            "candidate_id": p["candidate_id"],
            "name": p["name"],
            "district": p["district"],
            "address": p["address"],
            "lng": p["lng"],
            "lat": p["lat"],
            "land_type": p["land_type"],
            "source_type": "公开规划枢纽",
            "coordinate_source": _coord_label(p["coordinate_source"]),
            "note": "公开规划枢纽，场所级点位（附属建筑物地址）",
        })
    records.extend(poi_pool)
    fields = ["candidate_id", "name", "district", "address", "lng", "lat", "land_type", "source_type", "coordinate_source", "note"]
    with POOL_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    public_points = build_public_points()
    poi_pool = collect_poi_pool(public_points)
    poi_candidates = [poi_to_candidate(p) for p in poi_pool]
    write_candidates(public_points + poi_candidates + SAMPLE_POINTS)
    write_poi_pool(poi_pool)
    write_pool(public_points, poi_pool)
    public = sum(1 for p in public_points if p["source_type"] == "public_hub")
    pending = sum(1 for p in public_points if p["coordinate_source"] == "pending")
    print(f"public_hub={public}, poi_candidate={len(poi_pool)}, sample={len(SAMPLE_POINTS)}, coordinate_pending={pending}")
    print(f"candidates written: {CANDIDATES_PATH}")
    print(f"poi pool written: {POI_POOL_PATH}")
    print(f"candidate pool written: {POOL_PATH}")


if __name__ == "__main__":
    main()
