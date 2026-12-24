import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from config import CARD_DIR, CURRENT_SCENARIO, OUTPUT_DIR, SCENARIO_LABELS

SOURCE_LABELS = {
    "public_hub": "公开规划枢纽",
    "poi_candidate": "推断候选地块（非已建场站）",
    "sample": "示例演示点",
}
COORD_LABELS = {
    "geocode": "高德地理编码",
    "poi": "高德POI检索",
    "example": "示例坐标",
    "pending": "坐标待校对",
}


def ensure_dirs() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CARD_DIR.mkdir(parents=True, exist_ok=True)


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=lambda item: list(item)), encoding="utf-8")


def md_table(headers: List[str], rows: List[List[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        cells = [str(x).replace("|", "/").replace("\n", " ") for x in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def rule_tags(rule: Dict[str, Any]) -> List[str]:
    tags: List[str] = []
    if rule.get("scenario") not in ("general", CURRENT_SCENARIO):
        tags.append("非本次场景")
    if rule["evidence_type"] == "project_setting":
        tags.append("项目参数")
    if rule["evidence_type"] == "research_reference":
        tags.append("待人工复核")
    elif rule.get("source_url"):
        tags.append("政策依据")
    if rule["operator"] in ("required", "assessment_required"):
        tags.append("待人工复核")
    elif rule["evidence_type"] == "derived_from_policy":
        tags.append("待人工复核")
    if not tags:
        tags.append("待人工复核")
    return tags


def rule_policy_title(rule: Dict[str, Any], policy_index: Dict[str, Any]) -> str:
    if rule["policy_id"] == "PROJECT":
        return "项目参数"
    return policy_index.get(rule["policy_id"], {}).get("title", "未匹配政策")


def rule_rows(rules: List[Dict[str, Any]], policy_index: Dict[str, Any]) -> List[List[Any]]:
    rows = []
    for rule in rules:
        threshold = rule["threshold"]
        if threshold is None:
            threshold_text = "—"
        elif rule["unit"] == "land_use_category":
            threshold_text = str(threshold)
        else:
            threshold_text = f"{threshold} {rule['unit']}".strip()
        rows.append([
            rule["rule_id"],
            rule_policy_title(rule, policy_index),
            rule["clause_id"],
            rule["constraint_type"],
            threshold_text,
            rule["evidence_type"],
            "、".join(rule_tags(rule)),
            rule["applicability_note"],
        ])
    return rows


def candidate_rows(results: List[Dict[str, Any]]) -> List[List[Any]]:
    rows = []
    for item in results:
        failure = "；".join(f"{r['rule_id']} {r['message']}" for r in item["failures"]) or "—"
        rows.append([
            item["candidate_id"],
            item["name"],
            item["district"],
            item.get("address", "—"),
            SOURCE_LABELS.get(item.get("source_type", ""), item.get("source_type", "—")),
            COORD_LABELS.get(item.get("coordinate_source", ""), item.get("coordinate_source", "—")),
            item["status"],
            item["score"] if item["score"] is not None else "—",
            item["grade"],
            len(item["failures"]),
            len(item["pending_reviews"]),
            failure,
        ])
    return rows


def failure_rows(results: List[Dict[str, Any]]) -> List[List[Any]]:
    rows = []
    for item in results:
        for failure in item["failures"]:
            rows.append([
                item["candidate_id"],
                item["name"],
                failure["rule_id"],
                failure["clause_id"],
                failure["actual"],
                failure["threshold"],
                failure["evidence_text"],
                failure["applicability_note"],
            ])
    return rows


def blind_rows(blind_summary: List[Dict[str, Any]]) -> List[List[Any]]:
    return [[b["cluster_id"], b["district"], b["center_lng"], b["center_lat"], b["grid_count"], b["demand"], b["grid_ids"]] for b in blind_summary]


def sensitivity_rows(summary: List[Dict[str, Any]]) -> List[List[Any]]:
    return [[s["candidate_id"], s["name"], s["mean_rank"], s["rank_std"], s["best_rank"], s["worst_rank"], s["top3_appearances"]] for s in summary]


def check_rows(checks: List[Dict[str, Any]]) -> List[List[Any]]:
    return [[c["item"], "通过" if c["passed"] else "未通过", c["detail"]] for c in checks]


def build_report(result: Dict[str, Any]) -> str:
    rules = result["rules"]
    policy_index = result["policy_index"]
    non_scope_rules = [r for r in rules if "非本次场景" in rule_tags(r)]
    policy_rules = [r for r in rules if "政策依据" in rule_tags(r) and "非本次场景" not in rule_tags(r)]
    project_rules = [r for r in rules if "项目参数" in rule_tags(r) and "非本次场景" not in rule_tags(r)]
    review_rules = [r for r in rules if "待人工复核" in rule_tags(r) and "非本次场景" not in rule_tags(r)]

    params = result["params"]
    param_text = f"学校/医院最小距离：{params['school_min_m'] or '未指定'}米；配送服务半径：{params['service_radius_m'] or 3000}米"
    scenario_label = SCENARIO_LABELS.get(CURRENT_SCENARIO, CURRENT_SCENARIO)

    audit_path = OUTPUT_DIR / "extract_audit.json"
    audit_lines: List[str] = []
    if audit_path.exists():
        try:
            a = json.loads(audit_path.read_text(encoding="utf-8"))
            audit_lines.append(
                f"- LLM 规则抽取：{a['link_status'].get('ok', 0)}/{a['link_status'].get('ok', 0) + a['link_status'].get('parse_fail', 0) + a['link_status'].get('skipped', 0) + a['link_status'].get('error', 0)} 条款经对话模型处理，抽出 {a['extracted_rules']} 条候选；政策类基准 {a['extractable_total']} 条粗对齐覆盖 {a['covered_total']} 条（覆盖率 {a['coverage_rate']}）。"
            )
            rv = a.get("review", {})
            ds = a.get("draft_summary", {})
            if rv:
                audit_lines.append(f"- 55 条候选逐条复核：采纳 {rv.get('adopted', 0)}、待补字段 {rv.get('to_fill', 0)}、驳回 {rv.get('rejected', 0)}。")
            if ds:
                audit_lines.append(f"- 结构化进度：采纳成型 {ds.get('adopted', 0)}；复核通过 {ds.get('reviewed_pass', 0)}、调整 {ds.get('reviewed_adjust', 0)}；待办 {ds.get('todo', 0)}。外部参考、研究参数与非本次场景条目不进入硬约束引擎。")
            audit_lines.append("- 类型为关键词粗对齐，非字段级严格一致率，基准样本有限、未做大样本实测。")
        except Exception:
            audit_lines = []

    parts: List[str] = []
    parts.append(f"# 深圳{scenario_label}无人机场站选址评估报告（Python 原型）")
    parts.append(f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    parts.append(f"- 评估场景：{scenario_label}场站")
    parts.append(f"- 输入条件：{result['query']}")
    parts.append(f"- 解析参数：{param_text}")
    parts.append(f"- 单次评估耗时：{result['elapsed_seconds']} 秒（本地原型运行，不代表真实全域耗时）")
    parts.append("")

    parts.append("## 一、政策依据规则")
    parts.append(md_table(
        ["规则ID", "政策文件", "条款", "约束类型", "阈值/要求", "证据类型", "来源分类", "适用说明"],
        rule_rows(policy_rules, policy_index),
    ))
    parts.append("")

    parts.append("## 二、项目参数规则")
    parts.append(md_table(
        ["规则ID", "政策文件", "条款", "约束类型", "阈值/要求", "证据类型", "来源分类", "适用说明"],
        rule_rows(project_rules, policy_index),
    ))
    parts.append("")
    parts.append("> 项目参数是演示或内控设定，不能等同于政策强制条款；正式落地前需结合机型、运行类别、噪声评估、净空条件和主管部门意见确认。")
    parts.append("")

    parts.append("## 三、待人工复核规则")
    parts.append(md_table(
        ["规则ID", "政策文件", "条款", "约束类型", "阈值/要求", "证据类型", "来源分类", "适用说明"],
        rule_rows(review_rules, policy_index),
    ))
    parts.append("")

    parts.append("## 四、非本次场景规则（不纳入本次核验）")
    if non_scope_rules:
        parts.append(md_table(
            ["规则ID", "政策文件", "条款", "约束类型", "阈值/要求", "证据类型", "来源分类", "适用说明"],
            rule_rows(non_scope_rules, policy_index),
        ))
    else:
        parts.append("暂无。")
    parts.append("")

    parts.append("## 五、候选场站评估结果")
    parts.append(md_table(
        ["编号", "名称", "片区", "场所地址", "点位来源", "坐标来源", "状态", "评分", "分级", "失败项数", "待复核数", "否决/提示原因"],
        candidate_rows(result["results"]),
    ))
    parts.append("")

    parts.append("## 六、否决项与条款溯源")
    if failure_rows(result["results"]):
        parts.append(md_table(
            ["编号", "名称", "规则ID", "条款", "实际值", "阈值", "依据摘录", "适用说明"],
            failure_rows(result["results"]),
        ))
    else:
        parts.append("暂无否决项。")
    parts.append("")

    parts.append("## 七、服务盲区识别")
    parts.append(f"- 盲区簇数量：{len(result['blind_summary'])}")
    if blind_rows(result["blind_summary"]):
        parts.append(md_table(["盲区编号", "片区", "经度", "纬度", "覆盖网格数", "需求总量", "网格编号"], blind_rows(result["blind_summary"])))
    else:
        parts.append("当前示例需求网格均被通过候选点覆盖。")
    parts.append("")

    parts.append("## 八、权重敏感性与稳健性")
    if sensitivity_rows(result["sensitivity"]):
        parts.append(md_table(["编号", "名称", "平均排名", "排名标准差", "最好排名", "最差排名", "Top3出现次数"], sensitivity_rows(result["sensitivity"])))
    else:
        parts.append("暂无通过候选点。")
    parts.append("")

    parts.append("## 九、链路自检")
    parts.append(md_table(["检查项", "结果", "说明"], check_rows(result["checks"])))
    parts.append("")

    parts.append("## 十、数据边界")
    parts.append("- 公开规划枢纽按附属建筑物地址经高德地理编码/POI 检索校对坐标，属于场所级点位，不等于起降坪精确坐标；末端配送机巢精确落点未公开。")
    parts.append("- 40 个 POI 地块为高德检索的物流园、配送中心、快递转运与仓储场所级点位，标注为“推断候选地块，非已建场站”；软因子口径：配送需求分=用地基础档+周边餐饮/住宅密度微调，活动热度按用地性质映射（代理估计，非真实订单量或实测人流）；道路可达性暂以周边公交站数量与最近距离代理，待接入高德矢量路网；用地按类型兼容计分；竞争按周边同类物流点反向计分。分段为原型经验值；尚未接入真实订单/人口网格、路网里程与用地现状图斑，待真实数据替换后校准档位。")
    parts.append("- 公开枢纽软因子口径与候选地块一致：需求分=用地基础档+周边密度微调，热度按用地性质映射，可达性暂以公交站代理；学校/医院敏感距离、用地现状图斑与真实需求强度尚未接入实测，待接入真实空间数据后复核。")
    parts.append("- 需求/热度按用地性质与周边密度取值；可达性与竞争项档位边界（公交站 11/6/3/1、同类点 0/2/6/15/30）为基于当前 50 个样本人工设定的经验分段，弱档下探以加大对可达差、竞争激烈点位的惩罚；非政策规定、非模型回归拟合，待接入真实数据后重新测算并校准档位。")
    parts.append("- 管制空域、机场净空、生态红线、水源保护区、高压走廊、人口热力和噪声敏感点尚未接入真实空间数据。")
    parts.append("- 政策规则中标记为待人工复核的条目，需在接入真实数据并完成主管部门或专家复核后，再转为最终硬约束。")
    parts.extend(audit_lines)
    parts.append("- 标注为示例演示点的条目仅用于跑通硬否决与评分链路，不代表深圳已建场站。")
    return "\n".join(parts)


def write_cards(result: Dict[str, Any]) -> None:
    for item in result["approved"]:
        if item.get("source_type") != "public_hub":
            continue
        policy_passed = [r for r in item["rule_results"] if "政策依据" in r["tags"] and r["status"] == "passed"]
        project_passed = [r for r in item["rule_results"] if "项目参数" in r["tags"] and r["status"] == "passed"]
        pending = item["pending_reviews"]

        lines = [
            f"# {item['name']}（{item['candidate_id']}）",
            "",
            f"- 评估结论：{item['status']}，分级 {item['grade']}，综合评分 {item['score']}",
            f"- 所在片区：{item['district']}",
            f"- 场所地址：{item.get('address', '—')}",
            f"- 点位来源：{SOURCE_LABELS.get(item.get('source_type', ''), '—')}；坐标来源：{COORD_LABELS.get(item.get('coordinate_source', ''), '—')}",
            "",
            "## 政策依据核验",
        ]
        if policy_passed:
            for rule in policy_passed:
                lines.append(f"- {rule['rule_id']}｜{rule['clause_id']}：{rule['message']}（{rule['evidence_text']}）")
        else:
            lines.append("- 暂无已自动核验通过的政策依据项。")

        if project_passed:
            lines.append("")
            lines.append("## 项目参数核验")
            for rule in project_passed:
                lines.append(f"- {rule['rule_id']}｜阈值 {rule['threshold']}{rule['unit']}，实际值 {rule['actual']}，{rule['message']}")

        lines.append("")
        lines.append("## 待人工复核")
        if pending:
            for rule in pending:
                lines.append(f"- {rule['rule_id']}｜{rule['constraint_type']}：{rule['message']}；{rule['applicability_note']}")
        else:
            lines.append("- 暂无待复核项。")

        lines.append("")
        lines.append("## 软因子得分")
        lines.append(md_table(
            ["配送需求", "道路可达", "用地兼容", "重复布设"],
            [[item["demand_score"], item["access_score"], item["land_score"], item["competition_score"]]],
        ))
        write_text(CARD_DIR / f"{item['candidate_id']}.md", "\n".join(lines))


def build_prd(result: Dict[str, Any]) -> str:
    approved_count = len(result["approved"])
    rejected_count = len(result["rejected"])
    blind_count = len(result["blind_summary"])
    return f"""# 深圳物流配送无人机场站选址评估工作台｜一页 PRD

## 1. 背景与目标
面向规划从业者和低空物流基础设施前期选址，将政策规则、空间数据和自然语言需求整合为可追溯的场站评估工具，替代逐条人工比对，输出候选场站分级、适宜性说明和服务盲区判断。

## 2. 目标用户
- 城乡规划/交通规划编制人员；
- 低空物流基础设施项目前期研究人员；
- 评审场景中需要解释“为什么选这个点”的产品或方案人员。

## 3. 核心流程
自然语言输入 → 参数解析 → 规则核验 → 硬约束否决 → 软因子加权评分 → 约束自检 → 场站解释卡与报告生成。

## 4. 规则分层
- **政策依据**：来自国家、省、市公开文件和技术标准，保留条款、摘录、来源链接和适用范围。
- **项目参数**：演示或内控阈值，例如学校、医院200米缓冲；必须与政策依据分开标注。
- **待人工复核**：缺少空间数据、需噪声/净空/空域评估、研究参考参数或需主管部门确认的规则。
- **非本次场景**：医疗配送、政务飞行等规则不纳入本次物流配送核验。

## 5. 输入数据
- 候选场站：10 个公开规划枢纽（经地理编码/POI 校对坐标）+ 40 个高德检索的 POI 推断地块（物流园/配送中心/转运/仓储，非已建场站）；用地类型、敏感设施距离与按用地性质反推的需求/热度、可达与竞争因子得分；
- 空间数据（待接入）：POI、路网、用地、生态红线、水源保护区、机场净空、管制空域、订单/人口岗位、噪声敏感点；
- 规则库：政策条款、阈值、单位、证据类型和溯源链接。

## 6. 输出产物
- 候选场站分级表和排序；
- 否决项与条款溯源；
- 场站解释卡；
- 服务盲区簇；
- 权重敏感性与稳健性摘要；
- 一页评估报告和本 PRD。

## 7. 当前原型指标
- 通过场站：{approved_count} 个；否决场站：{rejected_count} 个；识别盲区簇：{blind_count} 个。
- 本地原型单次评估耗时：{result['elapsed_seconds']} 秒，不代表真实全域性能。

## 8. 边界与限制
公开枢纽按附属建筑物地址校对坐标，属于场所级点位，不等于起降坪精确坐标；末端配送机巢精确落点未公开。40 个 POI 地块为推断候选地块、非已建场站；配送需求分=用地基础档+周边餐饮/住宅密度微调、活动热度按用地性质映射（代理估计，非真实订单量或实测人流），道路可达性暂以公交站代理、待接高德矢量路网；经验分段待真实数据替换后校准；尚未接入真实订单/人口网格、路网里程与用地现状图斑；管制空域、净空、生态、水源等真实图层尚未接入。LLM 规则抽取已接入对话模型，55 条候选经逐条复核判定（采纳成型 3、复核通过 33、字段对齐调整 4、驳回 15）；外部参考、研究参数与非本次场景条目不进入硬约束引擎。

## 9. 下一步
1. 接入深圳真实 POI、路网、用地、生态红线和机场净空数据；
2. 用真实订单/人口网格、高德矢量路网里程替换当前用地反推与公交站代理得分，补充敏感设施距离实测；
3. 对待人工复核规则补充空间字段或专家确认结论；
4. 扩大 LLM 规则抽取的基准样本，开展字段级核对与阈值一致性校验。
"""


def export_csvs(result: Dict[str, Any]) -> None:
    candidate_path = OUTPUT_DIR / "candidate_results.csv"
    with candidate_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["编号", "名称", "片区", "场所地址", "点位来源", "坐标来源", "状态", "评分", "分级", "失败项数", "待复核数", "原因"])
        writer.writerows(candidate_rows(result["results"]))

    rule_path = OUTPUT_DIR / "rules_real.csv"
    with rule_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["规则ID", "政策文件", "条款", "约束类型", "阈值/要求", "证据类型", "来源分类", "适用说明"])
        writer.writerows(rule_rows(result["rules"], result["policy_index"]))


def write_outputs(result: Dict[str, Any]) -> None:
    ensure_dirs()
    write_text(OUTPUT_DIR / "evaluation_report.md", build_report(result))
    write_text(OUTPUT_DIR / "one_page_prd.md", build_prd(result))
    write_json(OUTPUT_DIR / "evaluation_result.json", result)
    export_csvs(result)
    write_cards(result)
