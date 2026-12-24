import statistics
from typing import Any, Dict, List, Set, Tuple

from engine import score_candidate


def rank_by_weights(candidates: List[Dict[str, Any]], weights: Dict[str, float]) -> List[Dict[str, Any]]:
    scored = [{**candidate, "score": score_candidate(candidate, weights)} for candidate in candidates]
    scored.sort(key=lambda item: item["score"], reverse=True)
    for index, item in enumerate(scored, 1):
        item["rank"] = index
    return scored


def sensitivity_summary(approved: List[Dict[str, Any]], weight_sets: Dict[str, Dict[str, float]]) -> Tuple[List[Dict[str, Any]], Set[str]]:
    if not approved:
        return [], set()

    ranks: Dict[str, List[int]] = {c["candidate_id"]: [] for c in approved}
    details: Dict[str, Dict[str, Any]] = {}
    top3: Set[str] = set()

    for _, weights in weight_sets.items():
        ranked = rank_by_weights(approved, weights)
        for item in ranked:
            ranks[item["candidate_id"]].append(item["rank"])
            details[item["candidate_id"]] = item
        top3.update(item["candidate_id"] for item in ranked[:3])

    summary: List[Dict[str, Any]] = []
    for candidate_id, rank_list in ranks.items():
        item = details[candidate_id]
        summary.append({
            "candidate_id": candidate_id,
            "name": item["name"],
            "mean_rank": round(statistics.mean(rank_list), 2),
            "rank_std": round(statistics.pstdev(rank_list), 2) if len(rank_list) > 1 else 0.0,
            "best_rank": min(rank_list),
            "worst_rank": max(rank_list),
            "top3_appearances": sum(rank <= 3 for rank in rank_list),
        })
    summary.sort(key=lambda row: (row["mean_rank"], row["rank_std"]))
    return summary, top3
