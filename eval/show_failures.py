import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "results"


def show_failures(filename=None):
    if filename:
        results_file = RESULTS_DIR / filename
    else:
        json_files = sorted(RESULTS_DIR.glob("*_results.json"), key=lambda p: p.stat().st_mtime)
        if not json_files:
            raise FileNotFoundError(f"No *_results.json files found in {RESULTS_DIR}")
        results_file = json_files[-1]

    print(f"Inspecting: {results_file.name}")

    with open(results_file, "r", encoding="utf-8") as file:
        data = json.load(file)

    failures = [r for r in data["results"] if not r["result_correct"]]
    print(f"Total failures: {len(failures)}")

    for item in failures:
        print("\n" + "=" * 60)
        print(f"Question ID: {item['id']} | Difficulty: {item['difficulty']}")
        if item.get("failure_type"):
            print(f"Failure Type: {item['failure_type']}")
        print(f"Question: {item['question']}")

        if item.get("needed_tables") is not None:
            print("Needed Tables:", item["needed_tables"])
        if item.get("expanded_tables") is not None:
            print("Tables Sent:  ", item["expanded_tables"])

        print("\nGold SQL:")
        print(item["gold_sql"])

        print("\nGenerated SQL:")
        print(item["generated_sql"])

        print("\nExecution successful:", item["execution_success"])
        if item.get("error"):
            print("Error:", item["error"])
        print("=" * 60)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else None
    show_failures(target)