import csv
import json
from pathlib import Path
from typing import Any, Dict, List

from config import OUTPUT_DIR, POLICIES_PATH, RULES_PATH

EXTRACT_PATH = OUTPUT_DIR / "extracted_rules.json"
REVIEW_CSV = OUTPUT_DIR / "review_rules.csv"
DRAFT_JSON = OUTPUT_DIR / "drafted_rules.json"
AUDIT_JSON = OUTPUT_DIR / "extract_audit.json"
AUDIT_MD = OUTPUT_DIR / "extract_audit.md"

TYPE_KEYWORDS: Dict[str, List[str]] = {
    "controlled_airspace": ["管制空域", "空域", "净空", "障碍"],
    "airspace_and_obstacle": ["空域", "净空", "障碍"],
    "ecological_farmland": ["生态", "农田", "红线", "耕地"],
    "ecological_water_bird": ["水源", "生态", "鸟类", "栖息地"],
    "sensitive_facility_assessment": ["敏感", "学校", "医院", "居住", "人口"],
    "sensitive_area_avoidance": ["敏感", "人口密集", "核心设施"],
    "noise_sensitive_distance": ["噪声", "敏感", "学校", "医院", "居住"],
    "research_sensitive_distance": ["敏感", "间距", "论文"],
    "high_voltage_corridor": ["高压", "走廊"],
    "service_radius": ["半径", "配送", "覆盖", "3公里", "3000"],
    "safety_distance_and_noise": ["噪声", "安全", "间距"],
    "noise_assessment": ["噪声", "声环境", "环评"],
    "hazardous_facility_distance": ["危险", "易燃易爆", "军事", "核", "距离"],
    "urban_safety_distance": ["安全距离", "重要设施", "300", "500"],
    "land_use_compatibility": ["用地", "适建", "用地分类"],
    "road_power_communication": ["道路", "供电", "通信", "交通"],
    "supporting_facilities": ["配套", "供水", "排水", "消防", "医疗"],
    "project_internal_safety_buffer": ["缓冲", "200米", "内控", "安全冗余"],
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def candidate_texts_by_policy(extract: Dict[str, Any]) -> Dict[str, str]:
    by_policy: Dict[str, List[str]] = {}
    for clause in extract.get("clauses", []):
        pid = clause.get("policy_id")
        for rule in clause.get("rules", []):
            text = f"{rule.get('constraint_type') or ''} {rule.get('evidence_text') or ''}"
            by_policy.setdefault(pid, []).append(text)
    return {pid: " ".join(texts) for pid, texts in by_policy.items()}


def main() -> None:
    baseline = load_json(RULES_PATH)
    extract = load_json(EXTRACT_PATH) if EXTRACT_PATH.exists() else {"meta": {}, "clauses": []}
    cand_texts = candidate_texts_by_policy(extract)

    covered: List[Dict[str, Any]] = []
    uncovered: List[Dict[str, Any]] = []
    non_extractable: List[Dict[str, Any]] = []

    for rule in baseline:
        pid = rule["policy_id"]
        ctype = rule["constraint_type"]
        item = {
            "rule_id": rule["rule_id"],
            "policy_id": pid,
            "constraint_type": ctype,
            "clause_id": rule.get("clause_id"),
        }
        if rule.get("evidence_type") == "project_setting" or pid == "PROJECT":
            non_extractable.append(item)
            continue
        keywords = TYPE_KEYWORDS.get(ctype, [])
        text = cand_texts.get(pid, "")
        hit = any(k in text for k in keywords) if keywords else False
        item["covered"] = hit
        (covered if hit else uncovered).append(item)

    extractable_total = len(covered) + len(uncovered)

    review: Dict[str, Any] = {"total": 0, "adopted": 0, "to_fill": 0, "rejected": 0, "rows": []}
    if REVIEW_CSV.exists():
        with REVIEW_CSV.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                verdict = row["复核结论"]
                review["total"] += 1
                if verdict == "采纳":
                    review["adopted"] += 1
                elif verdict == "待补字段":
                    review["to_fill"] += 1
                elif verdict == "驳回":
                    review["rejected"] += 1
                review["rows"].append({
                    "id": row["候选编号"], "verdict": verdict,
                    "baseline": row["对应基准"], "fix": row["需补/修正项"],
                })

    draft_summary: Dict[str, Any] = {"adopted": 0, "reviewed_pass": 0, "reviewed_adjust": 0, "drafted": 0, "todo": 0}
    if DRAFT_JSON.exists():
        draft_data = json.loads(DRAFT_JSON.read_text(encoding="utf-8"))
        draft_summary = {**draft_summary, **draft_data.get("meta", {}).get("counts", {})}
        draft_summary["todo"] = len(draft_data.get("todo", []))

    meta = extract.get("meta", {})
    audit = {
        "baseline_total": len(baseline),
        "extractable_total": extractable_total,
        "covered_total": len(covered),
        "uncovered_total": len(uncovered),
        "non_extractable_total": len(non_extractable),
        "coverage_rate": round(len(covered) / extractable_total, 3) if extractable_total else None,
        "link_status": meta.get("status_count", {}),
        "extracted_rules": meta.get("extracted_rules", 0),
        "covered": covered,
        "uncovered": uncovered,
        "non_extractable": non_extractable,
        "review": {k: review[k] for k in ("total", "adopted", "to_fill", "rejected")},
        "draft_summary": draft_summary,
        "review_rows": review["rows"],
        "boundary": (
            "约束类型为关键词粗对齐，非字段级严格一致率；基准样本 21 条，覆盖率为人工抽查口径，未做大样本实测（大样本实测本轮不做）。"
            "55 条候选逐条复核：采纳成型 3 条；复核通过 33 条、字段对齐调整 4 条；驳回 15 条。"
            "外部参考、研究参数与非本次场景条目不进入硬约束引擎；调整条目字段已对齐基准。"
            "parse_fail 多为责任主体、用地分类目录、发展导向等不构成选址约束的条款，未纳入候选规则。"
        ),
    }
    AUDIT_JSON.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# LLM 规则抽取核对摘要",
        "",
        f"- 人工基准规则：{audit['baseline_total']} 条（政策/研究类 {extractable_total} 条，项目内控 {audit['non_extractable_total']} 条）",
        f"- 粗对齐覆盖：{audit['covered_total']} 条（政策类覆盖率 {audit['coverage_rate']}）",
        f"- 未覆盖政策基准：{audit['uncovered_total']} 条",
        f"- LLM 抽出候选规则：{audit['extracted_rules']} 条",
        f"- 链路状态：{json.dumps(audit['link_status'], ensure_ascii=False)}",
        "",
        "## 逐条人工复核结论（55 条候选）",
        f"- 采纳：{review['adopted']} 条；待补字段：{review['to_fill']} 条；驳回：{review['rejected']} 条。",
        f"- 结构化进度：采纳成型 {draft_summary['adopted']}；复核通过 {draft_summary['reviewed_pass']}、调整 {draft_summary['reviewed_adjust']}；待办 {draft_summary['todo']}。",
        "- 外部参考、研究参数与非本次场景条目不进入硬约束引擎；调整条目字段已对齐基准。",
        "",
        "## 未覆盖政策基准（需人工判断 LLM 是否漏抽）",
    ]
    if uncovered:
        for item in uncovered:
            lines.append(f"- {item['rule_id']}｜{item['policy_id']}｜{item['constraint_type']}｜{item['clause_id']}")
    else:
        lines.append("暂无。")
    lines += ["", "## 非抽取对象（项目内控参数，不纳入 LLM 覆盖率）"]
    for item in non_extractable:
        lines.append(f"- {item['rule_id']}｜{item['constraint_type']}｜{item['clause_id']}")
    lines += ["", "## 口径边界", f"- {audit['boundary']}"]
    AUDIT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({k: audit[k] for k in ("baseline_total", "covered_total", "uncovered_total", "coverage_rate", "extracted_rules")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
