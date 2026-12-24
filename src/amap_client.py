import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE = "https://restapi.amap.com/v3"
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def _load_env() -> None:
    if os.getenv("AMAP_KEY", "").strip():
        return
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def _key() -> str:
    _load_env()
    return os.getenv("AMAP_KEY", "").strip()


def _get(path: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    key = _key()
    if not key:
        return None
    params = dict(params)
    params["key"] = key
    params["output"] = "JSON"
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if str(data.get("status")) == "1":
            return data
    except Exception:
        return None
    return None


def geocode(address: str, city: Optional[str] = None) -> Optional[Dict[str, Any]]:
    params: Dict[str, Any] = {"address": address}
    if city:
        params["city"] = city
    data = _get("/geocode/geo", params)
    if not data:
        return None
    geos = data.get("geocodes") or []
    if not geos:
        return None
    loc = geos[0].get("location", "")
    if "," not in loc:
        return None
    lng, lat = [float(x) for x in loc.split(",")]
    return {
        "address": geos[0].get("formatted_address", address),
        "lng": lng,
        "lat": lat,
        "district": geos[0].get("district", ""),
    }


def around(
    lng: float,
    lat: float,
    keywords: Optional[str] = None,
    types: Optional[str] = None,
    radius: int = 1000,
    offset: int = 20,
    page: int = 1,
) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {
        "location": f"{lng:.6f},{lat:.6f}",
        "radius": str(radius),
        "offset": str(offset),
        "page": str(page),
        "sortrule": "distance",
    }
    if keywords:
        params["keywords"] = keywords
    if types:
        params["types"] = types
    data = _get("/place/around", params)
    if not data:
        return []
    pois = data.get("pois") or []
    out: List[Dict[str, Any]] = []
    for p in pois:
        loc = p.get("location", "")
        if "," not in loc:
            continue
        plng, plat = [float(x) for x in loc.split(",")]
        out.append({
            "id": p.get("id"),
            "name": p.get("name"),
            "address": p.get("address") or "",
            "typecode": p.get("typecode"),
            "lng": plng,
            "lat": plat,
            "distance_m": float(p.get("distance") or 0),
        })
    return out


def place_text(keywords: str, city: Optional[str] = None, offset: int = 25) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"keywords": keywords, "offset": str(offset)}
    if city:
        params["city"] = city
        params["citylimit"] = "true"
    data = _get("/place/text", params)
    if not data:
        return []
    pois = data.get("pois") or []
    out: List[Dict[str, Any]] = []
    for p in pois:
        loc = p.get("location", "")
        if "," not in loc:
            continue
        lng, lat = [float(x) for x in loc.split(",")]
        out.append({
            "id": p.get("id"),
            "name": p.get("name"),
            "address": p.get("address") or p.get("formatted_address", ""),
            "district": p.get("adname") or p.get("district", ""),
            "typecode": p.get("typecode"),
            "lng": lng,
            "lat": lat,
        })
    return out
