import sqlglot
from sqlglot import exp

WRITE_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create)


def validate_sql(sql, real_tables):
    """Returns (True, "") if the query is safe to run, otherwise (False, reason).
    real_tables: a set of lowercase table names that exist in the database."""
    if not sql or not sql.strip():
        return False, "Empty query."

    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.SqlglotError as error:
        return False, f"Not valid SQL: {error}"

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return False, "Exactly one statement is allowed."

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        return False, "Only SELECT queries are allowed."
    if tree.find(*WRITE_NODES):
        return False, "Queries that change data are not allowed."

    # table names the query uses, ignoring names defined by WITH
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    used = {t.name.lower() for t in tree.find_all(exp.Table)} - cte_names
    unknown = used - set(real_tables)
    if unknown:
        return False, f"Unknown table(s): {', '.join(sorted(unknown))}"

    return True, ""

import sqlite3
from pathlib import Path


def execute_sql(sql, db_path):
    """Checks the query, then runs it on a read-only copy of the database."""
    path = Path(db_path).resolve().as_posix()
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        tables = {
            row[0].lower()
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        ok, reason = validate_sql(sql, tables)
        if not ok:
            raise ValueError(reason)
        return connection.execute(sql).fetchall()
    finally:
        connection.close()