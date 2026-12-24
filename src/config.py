from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
CARD_DIR = OUTPUT_DIR / "cards"

RULES_PATH = DATA_DIR / "policy_rules_real.json"
POLICIES_PATH = DATA_DIR / "policies_real.json"
CANDIDATES_PATH = DATA_DIR / "candidates.csv"
DEMAND_PATH = DATA_DIR / "demand_grid.csv"

DEFAULT_WEIGHTS = {
    "demand_score": 0.35,
    "access_score": 0.25,
    "land_score": 0.20,
    "competition_score": 0.20,
}

GRADE_RULES = [
    ("A", 80),
    ("B", 65),
    ("C", 50),
    ("D", 0),
]

FIELD_MAP = {
    "in_ecological_redline_or_prime_farmland": "in_protected_area",
    "consumer_delivery_service_radius_m": "service_radius_m",
    "medical_delivery_service_radius_m": "service_radius_m",
    "government_flight_service_radius_m": "service_radius_m",
    "school_hospital_residential_core_distance_m": "school_dist_m;hospital_dist_m;residential_dist_m",
    "school_dist_m;hospital_dist_m": "school_dist_m;hospital_dist_m",
}

WEIGHT_SETS = {
    "default": DEFAULT_WEIGHTS,
    "demand_priority": {"demand_score": 0.45, "access_score": 0.20, "land_score": 0.15, "competition_score": 0.20},
    "access_priority": {"demand_score": 0.20, "access_score": 0.45, "land_score": 0.15, "competition_score": 0.20},
    "land_priority": {"demand_score": 0.20, "access_score": 0.20, "land_score": 0.45, "competition_score": 0.15},
    "competition_priority": {"demand_score": 0.25, "access_score": 0.20, "land_score": 0.15, "competition_score": 0.40},
    "balanced": {"demand_score": 0.25, "access_score": 0.25, "land_score": 0.25, "competition_score": 0.25},
}

SOFT_FIELDS = ["demand_score", "access_score", "land_score", "competition_score"]

CURRENT_SCENARIO = "logistics"
SCENARIO_LABELS = {
    "logistics": "物流配送",
    "medical": "医疗配送",
    "government": "政务飞行",
    "general": "通用",
}
