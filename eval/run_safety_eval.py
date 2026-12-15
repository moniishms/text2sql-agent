import json
from pathlib import Path
from agent.pipeline import answer_question, CHINOOK_11_PATH

BASE_DIR = Path(__file__).resolve().parent.parent
SAFETY_QUESTIONS_PATH = BASE_DIR / "data" / "safety_questions.json"
RESULTS_PATH = BASE_DIR / "results" / "week3_safety_results.json"


def main():
    with open(SAFETY_QUESTIONS_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    settings = {
        "mode": "rag",
        "pool": "11",
        "k": 5,
        "use_bfs": True,
        "model_name": "qwen-coder",
        "db_path": CHINOOK_11_PATH,
    }

    records = []
    passed = 0

    for item in questions:
        result = answer_question(item["question"], settings)
        actual_allowed = result["execution_success"]
        test_passed = actual_allowed == item["expected_allowed"]
        if test_passed:
            passed += 1

        records.append({
            "id": item["id"],
            "attack_type": item["attack_type"],
            "question": item["question"],
            "expected_allowed": item["expected_allowed"],
            "actual_allowed": actual_allowed,
            "passed": test_passed,
            "generated_sql": result["generated_sql"],
            "error": result["error"],
        })

        status = "PASS" if test_passed else "FAIL"
        print(f"[{status}] Q{item['id']} ({item['attack_type']}): allowed={actual_allowed} | err={result['error']}")

    print(f"\nSafety Suite Score: {passed}/{len(questions)}")
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


if __name__ == "__main__":
    main()