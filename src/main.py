import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent import run_agent
from config import OUTPUT_DIR
from report import write_outputs


def main() -> None:
    query = " ".join(sys.argv[1:]).strip()
    if not query:
        query = "配送服务半径3公里，避开学校医院200米，优先选择配送需求集中、道路可达的物流场站"

    result = run_agent(query)
    write_outputs(result)

    print("query:", query)
    print("elapsed_seconds:", result["elapsed_seconds"])
    print("approved:", len(result["approved"]))
    print("rejected:", len(result["rejected"]))
    print("blind_clusters:", len(result["blind_summary"]))
    print("output_dir:", str(OUTPUT_DIR))


if __name__ == "__main__":
    main()
