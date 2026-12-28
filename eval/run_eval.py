import re
import json
import sqlglot
from sqlglot import exp
from pathlib import Path
from collections import Counter
from eval.load_spider import load_spider_dev

from agent.pipeline import (
    CHINOOK_11_PATH,
    DISTRACTOR_39_PATH,
    answer_question,
)
from safety.validator import execute_sql

BASE_DIR = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = BASE_DIR / "data" / "chinook_questions.json"
RESULTS_DIR = BASE_DIR / "results"

SETTINGS = {
    "dataset": "spider", 
    "spider_sample_size": 200,
    "spider_seed": 42,
    "model_name": "qwen-coder",
    "mode": "rag",
    "pool": "39",
    "k": 8,
    "use_bfs": True,
    "use_fk_hints": True,
    "use_col_check": True,
    "max_retries": 2,
}

if SETTINGS["dataset"] == "spider":
    SETTINGS["db_path"] = None  # set per question
    RUN_NAME = (
        f"spider_{SETTINGS['spider_sample_size']}"
        f"_{SETTINGS['mode']}"
        f"_k{SETTINGS['k']}"
        f"_r{SETTINGS['max_retries']}_v3"
    )
else:
    SETTINGS["db_path"] = (
        DISTRACTOR_39_PATH if SETTINGS["pool"] == "39" else CHINOOK_11_PATH
    )
    if SETTINGS["mode"] == "baseline":
        RUN_NAME = f"baseline_pool{SETTINGS['pool']}_r{SETTINGS['max_retries']}"
    else:
        RUN_NAME = (
            f"rag_pool{SETTINGS['pool']}_k{SETTINGS['k']}"
            f"_{'bfs' if SETTINGS['use_bfs'] else 'nobfs'}"
            f"_{'fk' if SETTINGS['use_fk_hints'] else 'nofk'}"
            f"_{'col' if SETTINGS['use_col_check'] else 'nocol'}"
            f"_r{SETTINGS['max_retries']}"
        )

RESULTS_JSON = RESULTS_DIR / f"{RUN_NAME}_results.json"
SUMMARY_FILE = RESULTS_DIR / f"{RUN_NAME}_summary.txt"


def tables_used(sql):
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return set()
    return {t.name.lower() for t in tree.find_all(exp.Table)}


def normalize_value(value):
    if isinstance(value, float):
        return round(value, 6)
    return value


def compare_results(generated_rows, gold_rows, gold_sql):
    generated = [tuple(normalize_value(v) for v in row) for row in generated_rows]
    expected = [tuple(normalize_value(v) for v in row) for row in gold_rows]

    if re.search(r"\bORDER\s+BY\b", gold_sql, re.IGNORECASE):
        return generated == expected

    return Counter(generated) == Counter(expected)


def classify_failure(result):
    if result["result_correct"]:
        return None
    if SETTINGS["mode"] == "rag" and not result["search_complete"]:
        return "search_missed_table"
    if not result["execution_success"]:
        return "execution_error"
    return "wrong_result"


def evaluate_question(item):
    question_id = item["id"]
    question = item["question"]
    gold_sql = item.get("gold_sql") or item["sql"]
    difficulty = item.get("difficulty", "unknown").lower()
    if difficulty == "med":
        difficulty = "medium"

    run_settings = dict(SETTINGS)
    if "db_path" in item:
        run_settings["db_path"] = Path(item["db_path"])
    db_path = run_settings["db_path"]

    print("\n" + "=" * 60)
    print(f"QUESTION {question_id} ({difficulty.upper()})")
    print("=" * 60)
    print("Question:", question)

    needed = tables_used(gold_sql)

    try:
        gold_rows = execute_sql(gold_sql, db_path)
    except Exception as error:
        print(f"Reference SQL failed: {error}")
        return {
            "id": question_id,
            "question": question,
            "difficulty": difficulty,
            "gold_sql": gold_sql,
            "result_correct": False,
            "execution_success": False,
            "search_complete": False,
            "error": f"Reference SQL failed: {error}",
        }

    pipeline_out = answer_question(question, run_settings)

    if SETTINGS["mode"] == "baseline":
        search_complete = True
    else:
        expanded = pipeline_out["expanded_tables"] or []
        search_complete = needed <= {t.lower() for t in expanded}
        print(f"Top-{SETTINGS['k']} retrieved: {pipeline_out['retrieved_tables']}")
        print(f"Tables sent ({len(expanded)}): {expanded}")
        print(f"Needed by correct SQL: {sorted(needed)} -> complete: {search_complete}")

    print("\nGenerated SQL:")
    print(pipeline_out["generated_sql"])

    result_correct = False
    if pipeline_out["execution_success"]:
        result_correct = compare_results(
            pipeline_out["rows"], gold_rows, gold_sql
        )
        print("\nResult:", "CORRECT" if result_correct else "INCORRECT")
    else:
        print("\nEvaluation failed:", pipeline_out["error"])

    result = {
        "id": question_id,
        "question": question,
        "difficulty": difficulty,
        "gold_sql": gold_sql,
        "retrieved_tables": pipeline_out["retrieved_tables"],
        "expanded_tables": pipeline_out["expanded_tables"],
        "needed_tables": sorted(needed),
        "search_complete": search_complete,
        "generated_sql": pipeline_out["generated_sql"],
        "execution_success": pipeline_out["execution_success"],
        "result_correct": result_correct,
        "attempts": pipeline_out["attempts"],
        "generation_time_seconds": pipeline_out["generation_time_seconds"],
        "prompt_tokens": pipeline_out["prompt_tokens"],
        "prompt_chars": pipeline_out["prompt_chars"],
        "generated_rows": pipeline_out["rows"],
        "gold_rows": gold_rows,
        "failure_type": None,
        "error": pipeline_out["error"],
    }
    result["failure_type"] = classify_failure(result)
    return result


def average(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else 0


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    if SETTINGS["dataset"] == "spider":
        questions = load_spider_dev(
            sample_size=SETTINGS["spider_sample_size"],
            seed=SETTINGS["spider_seed"],
        )
    else:
        if not SETTINGS["db_path"].exists():
            raise FileNotFoundError(f"Database not found: {SETTINGS['db_path']}")
        if not QUESTIONS_PATH.exists():
            raise FileNotFoundError(f"Questions JSON not found: {QUESTIONS_PATH}")
        with open(QUESTIONS_PATH, "r", encoding="utf-8") as file:
            questions = json.load(file)

    results = [evaluate_question(item) for item in questions]

    total = len(results)
    correct = sum(r["result_correct"] for r in results)
    executed = sum(r["execution_success"] for r in results)
    search_ok = sum(r["search_complete"] for r in results)
    accuracy = correct / total * 100 if total else 0
    execution_rate = executed / total * 100 if total else 0

    avg_tables = (
        average([len(r["expanded_tables"]) for r in results if r.get("expanded_tables") is not None])
        if SETTINGS["mode"] == "rag"
        else (39.0 if SETTINGS["pool"] == "39" else 11.0)
    )
    avg_tokens = average([r.get("prompt_tokens") for r in results])
    avg_chars = average([r.get("prompt_chars") for r in results])
    failure_counts = Counter(r.get("failure_type") for r in results if r.get("failure_type"))

    difficulty_scores = {}
    for level in ["easy", "medium", "hard"]:
        group = [r for r in results if r["difficulty"] == level]
        group_correct = sum(r["result_correct"] for r in group)
        difficulty_scores[level] = {
            "correct": group_correct,
            "total": len(group),
            "accuracy": round(group_correct / len(group) * 100, 2) if group else 0,
        }

    output = {
        "experiment": RUN_NAME,
        "settings": {k: str(v) for k, v in SETTINGS.items()},
        "total_questions": total,
        "executed_successfully": executed,
        "execution_rate": round(execution_rate, 2),
        "correct_answers": correct,
        "accuracy": round(accuracy, 2),
        "search_found_all_needed_tables": search_ok,
        "average_tables_sent": round(avg_tables, 2),
        "average_prompt_tokens": round(avg_tokens, 1),
        "average_prompt_chars": round(avg_chars, 1),
        "failure_counts": dict(failure_counts),
        "difficulty_scores": difficulty_scores,
        "results": results,
    }

    with open(RESULTS_JSON, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=4, default=str)

    summary = f"""TEXT-TO-SQL EVALUATION ({RUN_NAME})
========================================
Total Questions: {total}
Successfully Executed: {executed} ({execution_rate:.2f}%)
Correct Answers: {correct} ({accuracy:.2f}%)
Search found all needed tables: {search_ok}/{total}
Average tables sent: {avg_tables:.2f}
Average prompt tokens: {avg_tokens:.1f}
Average prompt characters: {avg_chars:.1f}
Failure types: {dict(failure_counts) if failure_counts else "No failures"}
Easy:   {difficulty_scores['easy']['correct']}/{difficulty_scores['easy']['total']} ({difficulty_scores['easy']['accuracy']}%)
Medium: {difficulty_scores['medium']['correct']}/{difficulty_scores['medium']['total']} ({difficulty_scores['medium']['accuracy']}%)
Hard:   {difficulty_scores['hard']['correct']}/{difficulty_scores['hard']['total']} ({difficulty_scores['hard']['accuracy']}%)
========================================
"""

    with open(SUMMARY_FILE, "w", encoding="utf-8") as file:
        file.write(summary)

    print("\n" + summary)


if __name__ == "__main__":
    main()