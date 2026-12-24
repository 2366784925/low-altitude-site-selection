import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = ROOT / "outputs" / "evaluation_result.json"
HTML_PATH = ROOT / "outputs" / "site_map.html"


def collect_points() -> list[dict]:
    data = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    points: list[dict] = []
    for r in data["results"]:
        if not r.get("lng") or not r.get("lat"):
            continue
        points.append({
            "id": r["candidate_id"],
            "name": r["name"],
            "district": r.get("district", ""),
            "address": r.get("address", ""),
            "lng": r["lng"],
            "lat": r["lat"],
            "grade": r.get("grade", "-"),
            "score": r.get("score"),
            "status": r["status"],
            "demand": r.get("demand_score"),
            "access": r.get("access_score"),
            "land": r.get("land_score"),
            "comp": r.get("competition_score"),
            "source": r.get("source_type", ""),
            "land_type": r.get("land_type", ""),
            "heat": r.get("heat_score"),
        })
    return points


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>深圳物流配送无人机场站适宜性分布</title>
<link rel="stylesheet" href="assets/leaflet.css">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; font-family: "Noto Sans SC", "Microsoft YaHei", system-ui, sans-serif; }
  #map { position: absolute; inset: 0; }
  .header {
    position: absolute; top: 12px; left: 50%; transform: translateX(-50%);
    z-index: 1000; background: rgba(255,255,255,.96); border-radius: 10px;
    padding: 10px 16px; box-shadow: 0 2px 10px rgba(0,0,0,.15); max-width: 92%;
  }
  .header h1 { font-size: 15px; color: #1a1a1a; }
  .header p { font-size: 11px; color: #666; margin-top: 3px; }
  .legend {
    position: absolute; bottom: 24px; left: 12px; z-index: 1000;
    background: rgba(255,255,255,.96); border-radius: 10px; padding: 10px 12px;
    box-shadow: 0 2px 10px rgba(0,0,0,.15); font-size: 12px;
  }
  .legend .row { display: flex; align-items: center; gap: 8px; margin: 4px 0; }
  .dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
  .note {
    position: absolute; bottom: 12px; right: 12px; z-index: 1000; max-width: 320px;
    background: rgba(255,255,255,.9); border-radius: 8px; padding: 8px 10px;
    font-size: 10px; color: #666; line-height: 1.6;
  }
  .popup { font-size: 12px; }
  .popup h3 { font-size: 13px; margin-bottom: 6px; }
  .popup .meta { color: #555; margin: 3px 0; }
  .popup .score { font-weight: 700; }
  .popup table { border-collapse: collapse; margin-top: 6px; width: 100%; }
  .popup td { padding: 2px 6px; border-bottom: 1px solid #eee; }
  .src-tag { display: inline-block; font-size: 10px; color: #fff; border-radius: 4px; padding: 1px 6px; background: #555; }
</style>
</head>
<body>
<div id="map"></div>
<div class="header">
  <h1>深圳物流配送无人机场站适宜性分布图（原型）</h1>
  <p>软因子为周边 1 公里 POI 代理指标经验分段；POI 地块为推断候选、非已建场站，待真实数据替换校准</p>
</div>
<div class="legend" id="legend"></div>
<div class="note">口径说明：公开规划枢纽按附属建筑物地址校对坐标，属场所级点位；末端配送机巢精确落点未公开。图中分级由代理指标加权得出，不代表最终选址结论。</div>

<script src="assets/leaflet.js"></script>
<script src="assets/leaflet-heat.js"></script>
<script>
const POINTS = __POINTS__;
const COLOR = { A: "#2e7d32", B: "#1976d2", C: "#ef6c00", D: "#9e9e9e", "-": "#9e9e9e" };
const SRC_LABEL = { public_hub: "公开规划枢纽", poi_candidate: "推断候选地块（非已建场站）", sample: "示例演示点" };

const map = L.map("map").setView([22.62, 114.13], 11);
L.tileLayer("https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}", {
  subdomains: "1234", maxZoom: 18, opacity: 0.5, attribution: "© 高德地图"
}).addTo(map);

const heatPoints = POINTS.map(p => [p.lat, p.lng, (Number(p.heat) || 60) / 100]);
L.heatLayer(heatPoints, {
  radius: 42, blur: 28, maxZoom: 15, opacity: 0.7,
  gradient: { 0.2: "#9ec9ff", 0.5: "#ffd27a", 0.8: "#ff8a65" }
}).addTo(map);

const markers = [];
POINTS.forEach(p => {
  const color = COLOR[p.grade] || COLOR["-"];
  const marker = L.circleMarker([p.lat, p.lng], {
    radius: p.grade === "A" ? 10 : 8,
    fillColor: color, color: "#fff", weight: 1.5, fillOpacity: 0.9
  }).addTo(map);
  const scoreText = p.score == null ? "—" : p.score;
  marker.bindPopup(`
    <div class="popup">
      <h3>${p.id} ${p.name}</h3>
      <div class="meta">${p.district}｜${p.address || "—"}</div>
      <div class="meta">来源：<span class="src-tag">${SRC_LABEL[p.source] || p.source}</span></div>
      <div class="meta score">分级 ${p.grade}｜综合评分 ${scoreText}</div>
      <table>
        <tr><td>配送需求</td><td>${p.demand}</td><td>道路可达</td><td>${p.access}</td></tr>
        <tr><td>用地兼容</td><td>${p.land}</td><td>重复布设</td><td>${p.comp}</td></tr>
        <tr><td>活动热度</td><td>${p.heat ?? "—"}</td><td>用地类型</td><td>${p.land_type || "—"}</td></tr>
      </table>
    </div>`);
  markers.push({ marker, p });
});

const legend = document.getElementById("legend");
["A", "B", "C"].forEach(g => {
  const row = document.createElement("div");
  row.className = "row";
  const count = POINTS.filter(x => x.grade === g).length;
  row.innerHTML = `<span class="dot" style="background:${COLOR[g]}"></span> 分级 ${g}（${count}）`;
  legend.appendChild(row);
});

const bounds = L.latLngBounds(markers.map(m => [m.p.lat, m.p.lng]));
map.fitBounds(bounds.pad(0.1));
</script>
</body>
</html>
"""


def main() -> None:
    points = collect_points()
    html = HTML_TEMPLATE.replace("__POINTS__", json.dumps(points, ensure_ascii=False))
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"points={len(points)} -> {HTML_PATH}")


if __name__ == "__main__":
    main()
