import re
import json
import time
import sqlite3
import ollama
import sqlglot

from sqlglot import exp
from pathlib import Path
from collections import Counter

from retriever import (
    retrieve_tables,
    expand_tables,
    graph,
    get_relevant_schema,
)


# ==================================================
# 1. CONFIGURATION AND EXPERIMENT SETTINGS
# ==================================================

MODEL_NAME = "qwen-coder"

K = 5            # how many tables the search picks
USE_BFS = True   # add linked tables using the foreign-key graph

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "data" / "chinook.db"
QUESTIONS_PATH = BASE_DIR / "data" / "chinook_questions.json"
RESULTS_DIR = BASE_DIR / "results"

# Change this name for every experiment so nothing gets overwritten
RUN_NAME = f"week2_rag_k{K}_{'bfs' if USE_BFS else 'nobfs'}"

RESULTS_JSON = RESULTS_DIR / f"{RUN_NAME}_results.json"
SUMMARY_FILE = RESULTS_DIR / f"{RUN_NAME}_summary.txt"


# ==================================================
# 2. CLEAN GENERATED SQL (same as Week 1)
# ==================================================

def clean_sql(response):
    response = response.strip()

    match = re.search(
        r"```(?:sql)?\s*(.*?)```",
        response,
        re.IGNORECASE | re.DOTALL,
    )
    if match:
        response = match.group(1).strip()

    match = re.search(
        r"\b(SELECT|WITH)\b.*?(?:;|$)",
        response,
        re.IGNORECASE | re.DOTALL,
    )
    if match:
        return match.group(0).strip()

    return response


# ==================================================
# 3. GENERATE SQL (same prompt as Week 1)
#    Now also returns the prompt size
# ==================================================

def generate_sql(question, schema_text):
    prompt = f"""
You are an expert SQLite Text-to-SQL assistant.

Your task is to convert a natural language question
into one correct SQLite SELECT query.

DATABASE SCHEMA:
{schema_text}

USER QUESTION:
{question}

RULES:
1. Return exactly one SQLite SELECT query.
2. Use only tables and columns present in the schema.
3. Never invent table names or column names.
4. Use correct JOIN conditions.
5. Use SQLite syntax.
6. Use aggregate functions when required.
7. Use GROUP BY when necessary.
8. Follow all conditions mentioned in the question.
9. Do not add unnecessary columns.
10. Return SQL only, without explanations.

SQL:
"""

    response = ollama.chat(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0},
    )

    sql = clean_sql(response.message.content)
    prompt_tokens = response.prompt_eval_count   # tokens Ollama read
    prompt_chars = len(prompt)                   # second check on prompt size
    return sql, prompt_tokens, prompt_chars


# ==================================================
# 4. EXECUTE SQL SAFELY (same as Week 1)
# ==================================================

def execute_sql(query):
    query = query.strip()

    if not query:
        raise ValueError("Empty SQL query.")

    if not re.match(r"^(SELECT|WITH)\b", query, re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed.")

    connection = sqlite3.connect(
        f"file:{DATABASE_PATH.resolve().as_posix()}?mode=ro",
        uri=True,
    )

    try:
        connection.execute("PRAGMA query_only = ON")
        cursor = connection.cursor()
        cursor.execute(query)
        return cursor.fetchall()
    finally:
        connection.close()


# ==================================================
# 5. COMPARE RESULTS (same as Week 1)
# ==================================================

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


# ==================================================
# 6. NEW: WHICH TABLES DOES THE CORRECT SQL NEED?
# ==================================================

def tables_used(sql):
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return set()
    return {t.name.lower() for t in tree.find_all(exp.Table)}


def classify_failure(result):
    """Say why a question failed, so the failure analysis is easy."""
    if result["result_correct"]:
        return None
    if not result["search_complete"]:
        return "search_missed_table"
    if not result["execution_success"]:
        return "execution_error"
    return "wrong_result"


# ==================================================
# 7. EVALUATE ONE QUESTION
# ==================================================

def evaluate_question(item):
    question_id = item["id"]
    question = item["question"]
    gold_sql = item["gold_sql"]
    difficulty = item["difficulty"].lower()

    if difficulty == "med":
        difficulty = "medium"

    print("\n" + "=" * 60)
    print(f"QUESTION {question_id} ({difficulty.upper()})")
    print("=" * 60)
    print("Question:", question)

    # 1. Search for the top K tables
    retrieved_tables = retrieve_tables(question, k=K)

    # 2. Optionally add linked tables using the foreign-key graph
    if USE_BFS:
        expanded_tables = sorted(expand_tables(retrieved_tables, graph))
    else:
        expanded_tables = sorted(retrieved_tables)

    # 3. Build the schema text from these tables only
    schema_text = get_relevant_schema(expanded_tables)

    # 4. Did the search find every table the correct SQL needs?
    needed = tables_used(gold_sql)
    search_complete = needed <= {t.lower() for t in expanded_tables}

    print(f"Top-{K} retrieved: {retrieved_tables}")
    print(f"Tables sent ({len(expanded_tables)}): {expanded_tables}")
    print(f"Needed by correct SQL: {sorted(needed)} -> complete: {search_complete}")

    result = {
        "id": question_id,
        "question": question,
        "difficulty": difficulty,
        "gold_sql": gold_sql,
        "retrieved_tables": retrieved_tables,
        "expanded_tables": expanded_tables,
        "needed_tables": sorted(needed),
        "search_complete": search_complete,
        "generated_sql": None,
        "execution_success": False,
        "result_correct": False,
        "generation_time_seconds": None,
        "prompt_tokens": None,
        "prompt_chars": None,
        "failure_type": None,
        "error": None,
    }

    try:
        gold_rows = execute_sql(gold_sql)
    except Exception as error:
        result["error"] = f"Reference SQL failed: {error}"
        print(result["error"])
        return result

    try:
        start_time = time.time()
        generated_sql, prompt_tokens, prompt_chars = generate_sql(question, schema_text)
        result["generation_time_seconds"] = round(time.time() - start_time, 3)
        result["generated_sql"] = generated_sql
        result["prompt_tokens"] = prompt_tokens
        result["prompt_chars"] = prompt_chars

        print("\nGenerated SQL:")
        print(generated_sql)

        generated_rows = execute_sql(generated_sql)
        result["execution_success"] = True

        result["result_correct"] = compare_results(generated_rows, gold_rows, gold_sql)
        result["generated_rows"] = generated_rows
        result["gold_rows"] = gold_rows

        print("\nResult:", "CORRECT" if result["result_correct"] else "INCORRECT")

    except Exception as error:
        result["error"] = str(error)
        print("\nEvaluation failed:", error)

    result["failure_type"] = classify_failure(result)
    return result


# ==================================================
# 8. MAIN
# ==================================================

def average(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else 0


def main():
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DATABASE_PATH}")
    if not QUESTIONS_PATH.exists():
        raise FileNotFoundError(f"Questions JSON not found: {QUESTIONS_PATH}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    with open(QUESTIONS_PATH, "r", encoding="utf-8") as file:
        questions = json.load(file)

    print("\n" + "=" * 60)
    print("TEXT-TO-SQL RAG EVALUATION")
    print("=" * 60)
    print("Experiment:", RUN_NAME)
    print("Model:", MODEL_NAME)
    print("K:", K, "| BFS:", USE_BFS)
    print("Total questions:", len(questions))

    results = [evaluate_question(item) for item in questions]

    total = len(results)
    correct = sum(r["result_correct"] for r in results)
    executed = sum(r["execution_success"] for r in results)
    search_ok = sum(r["search_complete"] for r in results)
    accuracy = correct / total * 100 if total else 0
    execution_rate = executed / total * 100 if total else 0

    avg_tables = average([len(r["expanded_tables"]) for r in results])
    avg_tokens = average([r["prompt_tokens"] for r in results])
    avg_chars = average([r["prompt_chars"] for r in results])
    failure_counts = Counter(r["failure_type"] for r in results if r["failure_type"])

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
        "model": MODEL_NAME,
        "k": K,
        "use_bfs": USE_BFS,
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

    summary = f"""TEXT-TO-SQL RAG EVALUATION
========================================

Experiment: {RUN_NAME}
Model: {MODEL_NAME}
K: {K} | BFS: {USE_BFS}

TOTAL PERFORMANCE
----------------------------------------
Total Questions: {total}
Successfully Executed: {executed} ({execution_rate:.2f}%)
Correct Answers: {correct} ({accuracy:.2f}%)

SEARCH QUALITY
----------------------------------------
Search found all needed tables: {search_ok}/{total}
Average tables sent: {avg_tables:.2f}
Average prompt tokens: {avg_tokens:.1f}
Average prompt characters: {avg_chars:.1f}

FAILURE TYPES
----------------------------------------
{dict(failure_counts) if failure_counts else "No failures"}

DIFFICULTY-WISE PERFORMANCE
----------------------------------------
Easy:   {difficulty_scores['easy']['correct']}/{difficulty_scores['easy']['total']}
Medium: {difficulty_scores['medium']['correct']}/{difficulty_scores['medium']['total']}
Hard:   {difficulty_scores['hard']['correct']}/{difficulty_scores['hard']['total']}
========================================
"""

    with open(SUMMARY_FILE, "w", encoding="utf-8") as file:
        file.write(summary)

    print("\n" + summary)
    print("Detailed results saved to:", RESULTS_JSON)
    print("Summary saved to:", SUMMARY_FILE)


if __name__ == "__main__":
    main()