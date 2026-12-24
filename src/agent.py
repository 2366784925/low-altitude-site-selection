import re
import time
from typing import Any, Dict, List, Optional

from blind_spots import find_blind_spots
from config import DEFAULT_WEIGHTS, WEIGHT_SETS
from engine import evaluate_candidate, load_candidates, load_policy_index, load_rules
from sensitivity import sensitivity_summary


def parse_intent(text: str) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "raw_text": text,
        "school_min_m": None,
        "hospital_min_m": None,
        "service_radius_m": None,
    }

    def to_meters(value: float, unit: str) -> float:
        return value * 1000 if unit in ("公里", "km") else value

    combo = re.search(r"(学校医院|医院学校).*?(\d+(?:\.\d+)?)\s*(米|m|公里|km)", text)
    if combo:
        value = to_meters(float(combo.group(2)), combo.group(3))
        params["school_min_m"] = value
        params["hospital_min_m"] = value
    else:
        school = re.search(r"学校.*?(\d+(?:\.\d+)?)\s*(米|m|公里|km)", text)
        hospital = re.search(r"医院.*?(\d+(?:\.\d+)?)\s*(米|m|公里|km)", text)
        if school:
            params["school_min_m"] = to_meters(float(school.group(1)), school.group(2))
        if hospital:
            params["hospital_min_m"] = to_meters(float(hospital.group(1)), hospital.group(2))

    radius = re.search(r"服务半径.*?(\d+(?:\.\d+)?)\s*(公里|km|米|m)", text)
    if radius:
        params["service_radius_m"] = to_meters(float(radius.group(1)), radius.group(2))

    return params


def apply_overrides(rules: List[Dict[str, Any]], params: Dict[str, Any]) -> List[Dict[str, Any]]:
    overridden: List[Dict[str, Any]] = []
    for rule in rules:
        item = dict(rule)
        if item["rule_id"] == "PR021":
            if params["school_min_m"] is not None:
                item["threshold"] = params["school_min_m"]
            if params["hospital_min_m"] is not None and params["hospital_min_m"] != params["school_min_m"]:
                item["threshold"] = f"学校{params['school_min_m']}m;医院{params['hospital_min_m']}m"
        if item["rule_id"] == "PR006" and params["service_radius_m"] is not None:
            item["threshold"] = params["service_radius_m"]
        overridden.append(item)
    return overridden


def run_self_check(rules: List[Dict[str, Any]], results: List[Dict[str, Any]], weights: Dict[str, float]) -> List[Dict[str, Any]]:
    policy_rules = [r for r in rules if r.get("source_url")]
    checks = [
        {
            "item": "评分权重和为1",
            "passed": abs(sum(weights.values()) - 1.0) < 1e-6,
            "detail": f"权重和={round(sum(weights.values()), 3)}",
        },
        {
            "item": "政策依据规则具备来源链接",
            "passed": all(bool(r.get("source_url")) for r in policy_rules),
            "detail": f"带来源规则数={len(policy_rules)}",
        },
        {
            "item": "项目参数规则已单独标注",
            "passed": any(r["evidence_type"] == "project_setting" for r in rules),
            "detail": "200米学校医院缓冲阈值标记为项目设定",
        },
        {
            "item": "否决候选均记录失败项",
            "passed": all(len(r["failures"]) > 0 for r in results if r["status"] == "rejected"),
            "detail": "失败项关联规则ID、条款依据和实际值",
        },
        {
            "item": "候选评分位于0—100区间",
            "passed": all(r["score"] is None or 0 <= r["score"] <= 100 for r in results),
            "detail": "通过候选参与加权评分，否决候选不计算评分",
        },
        {
            "item": "公开枢纽坐标来源可追溯",
            "passed": all(
                r.get("coordinate_source") in ("geocode", "poi")
                for r in results if r.get("source_type") == "public_hub"
            ),
            "detail": "公开枢纽坐标来自高德地理编码或POI检索；示例点坐标单独标注",
        },
    ]
    return checks


def run_agent(query: str, weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    started = time.perf_counter()
    weights = weights or DEFAULT_WEIGHTS
    params = parse_intent(query)

    rules = apply_overrides(load_rules(), params)
    policy_index = load_policy_index()
    candidates = load_candidates()
    results = [evaluate_candidate(candidate, rules, weights) for candidate in candidates]

    approved = [r for r in results if r["status"] == "approved"]
    rejected = [r for r in results if r["status"] == "rejected"]
    radius = params["service_radius_m"] or 3000
    uncovered, blind_summary = find_blind_spots(approved, radius)
    sensitivity, top3 = sensitivity_summary(approved, WEIGHT_SETS)
    checks = run_self_check(rules, results, weights)

    elapsed = round(time.perf_counter() - started, 3)

    return {
        "query": query,
        "params": params,
        "elapsed_seconds": elapsed,
        "rules": rules,
        "policy_index": policy_index,
        "results": results,
        "approved": approved,
        "rejected": rejected,
        "uncovered": uncovered,
        "blind_summary": blind_summary,
        "sensitivity": sensitivity,
        "top3": sorted(top3),
        "checks": checks,
        "weights": weights,
    }
