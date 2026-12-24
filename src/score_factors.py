import csv
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from amap_client import around

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CANDIDATES_PATH = DATA_DIR / "candidates.csv"
RADIUS_M = 1000

RAW_FIELDS = ["demand_raw", "bus_count", "min_bus_m", "rival_count", "heat_score"]

# 用地性质 → 需求强度分（0-100）。需求为地块类型反推的代理估计，非真实订单量。
LAND_DEMAND = {
    "商业服务业用地": 85,
    "工业用地": 72,
    "物流仓储用地": 82,
    "交通设施用地": 70,
    "公共管理与服务设施用地": 64,
    "居住用地": 66,
    "绿地与广场用地": 42,
}

# 用地性质 → 活动热度分（0-100）。热度为地块类型反推的代理估计，非实测人流。
LAND_HEAT = {
    "商业服务业用地": 88,
    "居住用地": 80,
    "工业用地": 66,
    "公共管理与服务设施用地": 66,
    "交通设施用地": 62,
    "物流仓储用地": 60,
    "绿地与广场用地": 58,
}

LAND_SCORE = {
    "物流仓储用地": 78,
    "交通设施用地": 78,
    "公共管理与服务设施用地": 72,
    "绿地与广场用地": 72,
    "工业用地": 70,
    "商业服务业用地": 65,
    "居住用地": 40,
}


def demand_score(land: str, raw: int) -> int:
    # 用地基础档位 + 周边餐饮/住宅 POI 密度微调（代理估计，非真实订单）。
    base = LAND_DEMAND.get(land, 60)
    adj = round((raw / 40 - 0.5) * 24)
    return max(40, min(95, base + adj))


def heat_score(land: str) -> int:
    return LAND_HEAT.get(land, 60)


def access_score(bus_count: int, min_dist: Optional[float]) -> int:
    # 过渡：以周边公交站代理道路可达性；后续接入高德矢量路网后改为路网距离/等级。
    # 弱档下探：可达性越差扣分越狠。
    base = 90 if bus_count >= 11 else 80 if bus_count >= 6 else 70 if bus_count >= 3 else 58 if bus_count >= 1 else 40
    if min_dist is not None and min_dist <= 200:
        base = min(95, base + 3)
    return base


def competition_score(n: int) -> int:
    # 对手越多分越低；竞争激烈的弱档下探更低。
    if n == 0:
        return 85
    if n <= 2:
        return 76
    if n <= 6:
        return 62
    if n <= 15:
        return 48
    if n <= 30:
        return 38
    return 28


def land_score(land: str) -> int:
    return LAND_SCORE.get(land, 60)


def score_point(row: Dict[str, str]) -> None:
    lng, lat = float(row["lng"]), float(row["lat"])
    land = row["land_type"]
    demand_raw = len(around(lng, lat, keywords="餐饮", radius=RADIUS_M)) + len(around(lng, lat, keywords="住宅小区", radius=RADIUS_M))
    bus = around(lng, lat, keywords="公交站", radius=RADIUS_M)
    bus_count = len(bus)
    min_bus = min((h["distance_m"] for h in bus), default=None)
    rivals = (
        len(around(lng, lat, keywords="物流园", radius=RADIUS_M))
        + len(around(lng, lat, keywords="仓储", radius=RADIUS_M))
        + len(around(lng, lat, keywords="快递", radius=RADIUS_M))
    )
    row["demand_score"] = str(demand_score(land, demand_raw))
    row["heat_score"] = str(heat_score(land))
    row["access_score"] = str(access_score(bus_count, min_bus))
    row["land_score"] = str(land_score(land))
    row["competition_score"] = str(competition_score(rivals))
    row["demand_raw"] = str(demand_raw)
    row["bus_count"] = str(bus_count)
    row["min_bus_m"] = "" if min_bus is None else str(round(min_bus, 1))
    row["rival_count"] = str(rivals)


def main(scope: str = "all") -> None:
    with CANDIDATES_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        if row["source_type"] == "sample" or not row["lng"] or not row["lat"]:
            continue
        if scope == "public_hub" and row["source_type"] != "public_hub":
            continue
        score_point(row)
        time.sleep(0.2)

    fields = list(rows[0].keys())
    for raw in RAW_FIELDS:
        if raw not in fields:
            fields.append(raw)

    with CANDIDATES_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    for r in rows:
        if r["source_type"] == "sample":
            continue
        print(
            r["candidate_id"], r["name"][:12],
            f"d={r['demand_raw']},bus={r['bus_count']},min={r['min_bus_m']},rival={r['rival_count']}",
            "→", r["demand_score"], r["access_score"], r["land_score"], r["competition_score"],
        )


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
