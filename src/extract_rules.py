import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import OUTPUT_DIR, POLICIES_PATH
from llm_client import chat, is_configured

EXTRACT_PATH = OUTPUT_DIR / "extracted_rules.json"

SYSTEM_PROMPT = (
    "你是低空物流无人机场站选址政策规则抽取助手。从给定政策条款中抽取与场站选址相关的约束规则，输出 JSON 数组。"
    "字段：clause_id（条款号，原文无则 null）、constraint_type（约束类型）、target_field（对应候选点字段，无法对应则 null）、"
    "operator（eq/lte/gte/required/assessment）、threshold（阈值数值，原文未给则 null，禁止编造）、unit（米/boolean/assessment/阈值类型）、"
    "evidence_type（explicit_principle/explicit_threshold/research_reference/project_setting）、evidence_text（忠于原文的摘录）、"
    "scenario（general/logistics）。"
    "规则：1. 只依据条款原文，禁止编造距离或阈值；2. 不输出 severity（硬/软约束由人工定级）；"
    "3. 区分法规条文、研究参考、项目内控参数，不能混为政策条款；4. 拿不准的字段留 null，不要猜测；5. 只输出 JSON，不要解释文字。"
)

EXTRACT_FIELDS = [
    "clause_id", "constraint_type", "target_field", "operator",
    "threshold", "unit", "evidence_type", "evidence_text", "scenario",
]


def chat_with_retry(messages: List[Dict[str, str]]) -> Optional[str]:
    raw = chat(messages)
    if raw is not None:
        return raw
    time.sleep(1.5)
    return chat(messages)


def build_messages(policy: Dict[str, Any], clause: Dict[str, Any]) -> List[Dict[str, str]]:
    user = (
        f"【政策标题】{policy.get('title', '')}\n"
        f"【层级】{policy.get('level', '')}\n"
        f"【条款原文】{clause.get('text', '')}\n"
        f"请按系统要求输出 JSON 数组。"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def parse_rules(raw: Optional[str]) -> List[Dict[str, Any]]:
    if not raw:
        return []
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        return []
    data = json.loads(match.group(0))
    if not isinstance(data, list):
        return []
    return [{k: item.get(k) for k in EXTRACT_FIELDS} for item in data if isinstance(item, dict)]


def main() -> None:
    policies = json.loads(POLICIES_PATH.read_text(encoding="utf-8"))
    configured = is_configured()
    clauses: List[Dict[str, Any]] = []
    status_count: Dict[str, int] = {"ok": 0, "skipped": 0, "parse_fail": 0, "error": 0}
    extracted_total = 0

    for policy in policies:
        for clause in policy.get("key_clauses", []):
            record: Dict[str, Any] = {
                "policy_id": policy.get("policy_id"),
                "clause_id": clause.get("clause_id"),
                "clause_text": clause.get("text", ""),
                "source_url": policy.get("source_url"),
                "status": "ok",
                "rules": [],
            }
            raw = chat_with_retry(build_messages(policy, clause))
            if raw is None:
                record["status"] = "skipped"
            else:
                try:
                    record["rules"] = parse_rules(raw)
                    for rule in record["rules"]:
                        if not rule.get("clause_id"):
                            rule["clause_id"] = clause.get("clause_id")
                    if not record["rules"]:
                        record["status"] = "parse_fail"
                except Exception:
                    record["status"] = "parse_fail"
            status_count[record["status"]] += 1
            extracted_total += len(record["rules"])
            clauses.append(record)
            time.sleep(0.3)

    summary = {
        "configured": configured,
        "total_clauses": len(clauses),
        "extracted_rules": extracted_total,
        "status_count": status_count,
        "note": "LLM 抽取候选规则需人工核对 severity 定级与阈值；未配置模型时整批为 skipped。",
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACT_PATH.write_text(
        json.dumps({"meta": summary, "clauses": clauses}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
