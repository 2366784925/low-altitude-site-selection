import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs"
DATA_DIR = ROOT / "data"
EXTRACT_PATH = OUTPUT_DIR / "extracted_rules.json"
REVIEW_CSV = OUTPUT_DIR / "review_rules.csv"
POLICIES_PATH = DATA_DIR / "policies_real.json"
DRAFT_JSON = OUTPUT_DIR / "drafted_rules.json"

# 编号 -> (target_field, operator, threshold, unit, severity, scenario, evidence_type, note)
DRAFT = {
    # 空域·净空·障碍
    "01": ("controlled_airspace_overlap", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "管制空域范围需接真实空域图层，不能凭直线距离推断"),
    "15": ("flight_restriction_or_airport_clearance_conflict", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "避让飞行限制区"),
    "16": ("flight_restriction_or_airport_clearance_conflict", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "净空与飞行可行性论证，待净空图层"),
    "17": ("approach_obstacle_conflict", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "高层建筑、山体进近起降障碍物避让"),
    "28": ("airport_clearance_conflict", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "机场净空保护区/障碍物限制面"),
    "37": ("airport_clearance_conflict", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "场址净空条件"),
    "38": ("approach_obstacle_conflict", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "场地开阔度与障碍物评估"),

    # 生态·水源
    "12": ("in_ecological_redline_or_prime_farmland", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "避让生态保护红线、永久基本农田"),
    "13": ("ecological_protection_assessment", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "水源/动植物保护区选址专题论证"),
    "23": ("in_ecological_redline_or_prime_farmland", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "保护区域避让，字段对齐生态红线/基本农田"),
    "42": ("ecological_water_mineral_bird_habitat_conflict", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "生态/水源/矿藏/鸟类栖息地避让"),
    "43": ("ecological_protection_consent", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "涉敏感区需主管部门书面意见，程序复核项"),

    # 噪声·环评
    "19": ("noise_impact_assessment_required", "eq", True, "boolean", "hard_candidate", "general", "explicit_principle", "噪声限值评估，距离不能替代噪声模拟/实测"),
    "20": ("environmental_impact_assessment", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "环境影响评价程序项"),
    "21": ("noise_reduction_research", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "噪声专项研究与降噪方案"),
    "35": ("school_dist_m;hospital_dist_m;residential_dist_m", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "噪声敏感区影响，非统一 200 米禁入"),
    "44": ("school_residential_sanatorium_noise_assessment", "required", "GB 55016", "standard", "hard_candidate", "general", "explicit_principle", "噪声敏感区评估，限值符合 GB 55016"),

    # 安全距离
    "14": ("near_high_voltage_corridor", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "载客载货场景避让高压走廊"),
    "18": ("safety_distance_and_noise_compliance", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "安全间距评估，公开规划未给统一数值"),
    "30": ("population_dense_or_core_facility_conflict", "eq", False, "boolean", "hard_candidate", "general", "explicit_principle", "规避人口密集区、重要核心设施"),
    "36": ("military_nuclear_oil_gas_power_distance_m", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "高危设施安全距离评估，征求意见稿无统一数值"),
    "45": ("hazardous_or_important_facility_distance_m", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "敏感/高危设施安全距离评估"),
    "48": ("safety_distance_consultation", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "合规评估与征询部门意见，程序复核项"),

    # 采纳成型
    "08": ("consumer_delivery_service_radius_m", "lte", 3000, "m", "soft_candidate_or_scenario_hard", "logistics", "explicit_threshold", "仅限消费类即时配送场景"),
    "46": ("hazardous_or_important_facility_distance_m", "gte", 500, "m", "soft_reference_or_project_parameter", "general", "explicit_threshold", "非城市密集区，仅限列举高危/重要设施；团标非强制"),
    "47": ("hazardous_or_important_facility_distance_m", "gte", 300, "m", "soft_reference_or_project_parameter", "general", "explicit_threshold", "城市密集区，仅限列举高危/重要设施；团标非强制"),

    # 本轮补结构化（原 todo）
    "04": ("school_hospital_residential_nearby", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "敏感设施综合条件评估，非 200 米禁入"),
    "05": ("school_hospital_residential_nearby", "assessment_required", None, "assessment", "hard_candidate", "general", "explicit_principle", "鼓励复合建设场景，需安全环境评估，非禁入"),
    "07": ("planning_principle", "assessment_required", None, "assessment", "soft_candidate", "general", "explicit_principle", "规划总纲，不直接生成阈值，作约束与软因子分类依据"),
    "09": ("medical_delivery_service_radius_m", "gte", 3000, "m", "soft_candidate", "medical", "explicit_threshold", "医疗配送覆盖优先级，非到医院距离；本次物流场景不纳入"),
    "10": ("government_flight_service_radius_m", "lte", 2000, "m", "soft_candidate_or_scenario_hard", "government", "explicit_threshold", "政务飞行服务半径；非本次物流场景"),
    "22": ("in_urban_development_boundary", "eq", True, "boolean", "hard_candidate", "general", "explicit_principle", "新增用地须在城镇开发边界内，待接用地图层复核"),
    "26": ("land_type", "in", "商业服务业用地;工业用地;物流仓储用地;交通设施用地;公共管理与服务设施用地;绿地与广场用地;公用设施用地", "land_use_category", "hard_candidate", "general", "derived_from_policy", "用地兼容白名单，以最新深标与主管部门解释为准"),
    "39": ("road_dist_m;power_communication_available", "lte", None, "m/boolean", "soft_candidate", "general", "explicit_principle", "道路供电通信配套，转软因子；距离阈值项目设定"),
    "49": ("road_water_power_communication_fire_medical_available", "required", None, "assessment", "soft_candidate", "general", "explicit_principle", "道路/市政/消防医疗配套，配套完善度软因子"),
    "51": ("ground_vertiport_point_area", "gte", 900, "㎡", "soft_reference_or_project_parameter", "general", "external_reference", "广州外地指引，地面起降点场地规模参考，非深圳强制依据"),
    "52": ("elevated_vertiport_point_area", "gte", 400, "㎡", "soft_reference_or_project_parameter", "general", "external_reference", "广州外地指引，高架起降点场地规模参考，非深圳强制依据"),
    "53": ("ground_vertiport_total_area", "gte", 3000, "㎡", "soft_reference_or_project_parameter", "general", "external_reference", "广州外地指引，地面起降场场地规模参考，非深圳强制依据"),
    "54": ("elevated_vertiport_area", "gte", 2000, "㎡", "soft_reference_or_project_parameter", "general", "external_reference", "广州外地指引，高架起降场场地规模参考，非深圳强制依据"),
    "55": ("school_hospital_residential_core_distance_m", "gte", 100, "m", "project_parameter_only", "general", "research_reference", "学术论文参数，非政策强制；仅用于敏感性分析/内控对照"),
}

# 复核决策：编号 -> (decision, note)；decision: pass / adjust
REVIEW = {
    "18": ("adjust", "字段名对齐基准 safety_distance_and_noise_compliance"),
    "19": ("adjust", "字段名对齐基准 noise_impact_assessment_required，布尔触发"),
    "23": ("adjust", "字段名对齐基准 in_ecological_redline_or_prime_farmland"),
    "38": ("adjust", "字段名对齐基准 approach_obstacle_conflict"),
}

PASS_IDS = ["01", "12", "13", "14", "15", "16", "17", "20", "21", "28", "30", "35", "36", "37", "42", "43", "44", "45", "48"]
for cid in PASS_IDS:
    REVIEW[cid] = ("pass", "字段、operator、阈值、定级与基准/原文一致")

# 原 14 条待补条目：用户确认通过结构化
NEW_PASS_IDS = ["04", "05", "07", "09", "10", "22", "26", "39", "49", "51", "52", "53", "54", "55"]
for cid in NEW_PASS_IDS:
    REVIEW[cid] = ("pass", "用户确认字段、阈值与定级；外部参考/研究参数与非本次场景条目不进入硬约束引擎")


def main() -> None:
    extract = json.loads(EXTRACT_PATH.read_text(encoding="utf-8"))
    policies = {p["policy_id"]: p for p in json.loads(POLICIES_PATH.read_text(encoding="utf-8"))}

    cand_by_id: dict[str, dict] = {}
    n = 0
    for clause in extract["clauses"]:
        for rule in clause["rules"]:
            n += 1
            cand_by_id[f"{n:02d}"] = {"clause": clause, "rule": rule}

    review_rows = list(csv.DictReader(REVIEW_CSV.open(encoding="utf-8-sig", newline="")))
    drafted: list[dict] = []
    todo: list[dict] = []
    status_map: dict[str, str] = {}
    field_map: dict[str, str] = {}

    for row in review_rows:
        cid = row["候选编号"]
        verdict = row["复核结论"]
        cand = cand_by_id[cid]
        clause, rule = cand["clause"], cand["rule"]
        policy = policies.get(clause["policy_id"], {})
        base = {
            "source_candidate_id": cid,
            "policy_id": clause["policy_id"],
            "clause_id": clause["clause_id"],
            "constraint_type": rule.get("constraint_type") or "",
            "evidence_text": rule.get("evidence_text") or "",
            "source_url": policy.get("source_url"),
            "baseline_rule_id": row["对应基准"],
        }
        if verdict == "驳回":
            status_map[cid] = "驳回"
            field_map[cid] = ""
            continue

        if cid in DRAFT:
            field, op, thr, unit, sev, scenario, ev_type, note = DRAFT[cid]
            if verdict == "采纳":
                status = "adopted"
                decision, rnote = "na", "采纳成型，字段已齐"
            elif cid in REVIEW:
                decision, rnote = REVIEW[cid]
                status = "reviewed_pass" if decision == "pass" else "reviewed_adjust"
            else:
                status = "drafted"
                decision, rnote = "pending", "本轮新补结构化，待复核"
            drafted.append({
                **base,
                "review_status": status,
                "review_decision": decision,
                "review_note": rnote,
                "target_field": field,
                "operator": op,
                "threshold": thr,
                "unit": unit,
                "severity": sev,
                "scenario": scenario,
                "evidence_type": ev_type,
                "applicability_note": note,
            })
            status_map[cid] = status
            field_map[cid] = field
        else:
            todo.append({**base, "review_status": "todo", "gap": "字段/阈值/定级待补，未纳入本轮结构化"})
            status_map[cid] = "todo"
            field_map[cid] = ""

    counts: dict[str, int] = {}
    for item in drafted:
        counts[item["review_status"]] = counts.get(item["review_status"], 0) + 1
    counts["todo"] = len(todo)

    result = {
        "meta": {
            "counts": counts,
            "note": "复核为依据基准规则与政策原文的逐条核对建议，最终待用户确认；已结构化条目在补齐复核前不进入硬约束引擎。assessment_required 表示待现场/图层/主管部门复核，不代表已具备可计算阈值。未做大样本实测。",
        },
        "drafted": drafted,
        "todo": todo,
    }
    DRAFT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    fields = ["候选编号", "政策", "条款", "模型类型", "模型字段", "模型判断", "模型阈值", "证据类型", "复核结论", "对应基准", "需补/修正项", "备注", "补齐状态", "补齐字段"]
    with REVIEW_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in review_rows:
            row["补齐状态"] = status_map[row["候选编号"]]
            row["补齐字段"] = field_map.get(row["候选编号"], "")
            writer.writerow({k: row.get(k, "") for k in fields})

    print(json.dumps(counts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
