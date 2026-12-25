import json
import random
from pathlib import Path

SPIDER_DIR = Path("data/spider/spider_data")
DEV_JSON = SPIDER_DIR / "dev.json"
DB_DIR = SPIDER_DIR / "database"


def load_spider_dev(sample_size: int | None = None, seed: int = 42) -> list[dict]:
    with DEV_JSON.open("r", encoding="utf-8") as f:
        raw_items = json.load(f)

    dataset = []
    missing = 0

    for idx, item in enumerate(raw_items):
        db_id = item["db_id"]
        db_path = DB_DIR / db_id / f"{db_id}.sqlite"
        if not db_path.exists():
            missing += 1
            continue

        dataset.append({
            "id": idx + 1,
            "db_id": db_id,
            "db_path": str(db_path),
            "question": item["question"],
            "sql": item["query"],
        })

    if missing:
        print(f"Warning: skipped {missing} questions with missing SQLite files.")

    if sample_size is not None and sample_size < len(dataset):
        rng = random.Random(seed)
        dataset = rng.sample(dataset, sample_size)

    return dataset


if __name__ == "__main__":
    all_items = load_spider_dev()
    sample_200 = load_spider_dev(sample_size=200, seed=42)

    print(f"Total Spider dev questions loaded: {len(all_items)}")
    print(f"Unique databases in dev: {len({x['db_id'] for x in all_items})}")
    print(f"Sampled for Day 6 baseline: {len(sample_200)}")
    print("\nFirst 3 sample items:")
    for item in sample_200[:3]:
        print(f"  [{item['db_id']}] {item['question']}")
        print(f"    SQL: {item['sql']}")
        print(f"    DB:  {item['db_path']}")