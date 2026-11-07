
import sqlite3

# 1. Connect to the Chinook database
conn = sqlite3.connect("data/chinook.db")

# 2. Get all table names
tables = conn.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
""").fetchall()

# 3. Inspect foreign keys in every table
for (table,) in tables:

    foreign_keys = conn.execute(
        f"PRAGMA foreign_key_list('{table}')"
    ).fetchall()

    # 4. Display the relationships
    for fk in foreign_keys:
        print(
            table, "->", fk[2],
            "|", fk[3], "=", fk[4]
        )

# 5. Close the database connection
conn.close()
