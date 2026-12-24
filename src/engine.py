import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import CURRENT_SCENARIO, DEFAULT_WEIGHTS, FIELD_MAP, GRADE_RULES, RULES_PATH, POLICIES_PATH, CANDIDATES_PATH


def load_json(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _read_candidates(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(normalize_row(row))
    return rows


def normalize_row(row: Dict[str, str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in row.items():
        if value is None:
            continue
        text = str(value).strip()
        if text.lower() in ("true", "false"):
            out[key] = text.lower() == "true"
        else:
            try:
                out[key] = float(text) if "." in text else int(text)
            except ValueError:
                out[key] = text
    return out


def parse_threshold_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    return [x.strip() for x in str(value).split(";") if x.strip()]


def coerce(value: Any, threshold: Any) -> Any:
    if value is None:
        return None
    if isinstance(threshold, bool):
        return str(value).lower() == "true"
    if threshold is None:
        return value
    if isinstance(threshold, (int, float)):
        return float(value)
    return str(value)


def compare(actual: Any, operator: str, threshold: Any) -> bool:
    if operator == "gte":
        return actual >= threshold
    if operator == "lte":
        return actual <= threshold
    if operator == "eq":
        return actual == threshold
    if operator == "in":
        return str(actual) in parse_threshold_list(threshold)
    return False


def is_hard_rule(rule: Dict[str, Any]) -> bool:
    return rule["severity"].startswith("hard") or rule["severity"] == "project_internal_hard_constraint"


def rule_tags(rule: Dict[str, Any], status: str) -> List[str]:
    tags: List[str] = []
    if rule["evidence_type"] == "project_setting":
        tags.append("项目参数")
    if rule["evidence_type"] == "research_reference":
        tags.append("待人工复核")
    elif rule.get("source_url"):
        tags.append("政策依据")
    if status.startswith("pending"):
        tags.append("待人工复核")
    if not tags:
        tags.append("待人工复核")
    return tags


def evaluate_rule(rule: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
    out_of_scope = rule.get("scenario") not in ("general", CURRENT_SCENARIO)
    if out_of_scope:
        return {
            "rule_id": rule["rule_id"],
            "policy_id": rule["policy_id"],
            "clause_id": rule["clause_id"],
            "constraint_type": rule["constraint_type"],
            "target_field": rule["target_field"],
            "severity": rule["severity"],
            "is_hard": False,
            "evidence_type": rule["evidence_type"],
            "tags": ["非本次场景"],
            "status": "out_of_scope",
            "actual": None,
            "threshold": rule["threshold"],
            "unit": rule["unit"],
            "evidence_text": rule["evidence_text"],
            "applicability_note": rule["applicability_note"],
            "source_url": rule.get("source_url"),
            "message": "非本次物流配送场景，不纳入本次核验",
        }

    if rule["target_field"] in FIELD_MAP:
        mapped_fields = [x.strip() for x in FIELD_MAP[rule["target_field"]].split(";") if x.strip()]
    else:
        fields = [f.strip() for f in rule["target_field"].split(";") if f.strip()]
        mapped_fields = [FIELD_MAP.get(f, f) for f in fields]

    if rule["operator"] in ("required", "assessment_required"):
        status = "pending_assessment"
        actual = None
        message = "需结合现场、噪声、净空、空域或主管部门意见复核"
    else:
        missing = [f for f in mapped_fields if f not in candidate or candidate.get(f) in (None, "")]
        if missing:
            status = "pending_missing"
            actual = None
            message = f"缺少候选点数据字段: {','.join(missing)}"
        else:
            actuals = [coerce(candidate[f], rule["threshold"]) for f in mapped_fields]
            threshold = rule["threshold"]
            if rule["operator"] == "in":
                threshold = parse_threshold_list(threshold)
            ok = all(compare(a, rule["operator"], threshold) for a in actuals)
            status = "passed" if ok else "failed"
            actual = ";".join(str(a) for a in actuals)
            message = "满足规则" if ok else "未满足规则"

    if rule["evidence_type"] == "research_reference" and status == "failed":
        status = "pending_reference"
        message = f"研究参考参数未满足（实际 {actual}，阈值 {rule['threshold']} {rule['unit']}），需人工复核是否纳入内控阈值"

    return {
        "rule_id": rule["rule_id"],
        "policy_id": rule["policy_id"],
        "clause_id": rule["clause_id"],
        "constraint_type": rule["constraint_type"],
        "target_field": rule["target_field"],
        "severity": rule["severity"],
        "is_hard": is_hard_rule(rule),
        "evidence_type": rule["evidence_type"],
        "tags": rule_tags(rule, status),
        "status": status,
        "actual": actual,
        "threshold": rule["threshold"],
        "unit": rule["unit"],
        "evidence_text": rule["evidence_text"],
        "applicability_note": rule["applicability_note"],
        "source_url": rule.get("source_url"),
        "message": message,
    }


def score_candidate(candidate: Dict[str, Any], weights: Dict[str, float]) -> float:
    return round(sum(weights[key] * float(candidate[key]) for key in weights), 2)


def grade_for_score(score: float) -> str:
    for label, min_score in GRADE_RULES:
        if score >= min_score:
            return label
    return "D"


def evaluate_candidate(candidate: Dict[str, Any], rules: List[Dict[str, Any]], weights: Dict[str, float]) -> Dict[str, Any]:
    results = [evaluate_rule(rule, candidate) for rule in rules]
    failures = [r for r in results if r["status"] == "failed" and r["is_hard"]]
    pending = [r for r in results if r["status"].startswith("pending")]

    status = "rejected" if failures else "approved"
    score = score_candidate(candidate, weights) if status == "approved" else None
    grade = grade_for_score(score) if score is not None else "-"

    return {
        **candidate,
        "status": status,
        "score": score,
        "grade": grade,
        "rule_results": results,
        "failures": failures,
        "pending_reviews": pending,
    }


def load_policy_index() -> Dict[str, Dict[str, Any]]:
    return {item["policy_id"]: item for item in load_json(POLICIES_PATH)}


def load_rules() -> List[Dict[str, Any]]:
    return load_json(RULES_PATH)


def load_candidates() -> List[Dict[str, Any]]:
    return _read_candidates(CANDIDATES_PATH)
