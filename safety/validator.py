import sqlite3
from pathlib import Path
import sqlglot
from sqlglot import exp

WRITE_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
)


class SafetyViolationError(ValueError):
    """Raised when generated SQL violates read-only AST or schema policies."""


def validate_sql(sql, real_tables):
    """Returns (True, "") if the query is safe to run, otherwise (False, reason).
    real_tables: an iterable of table names that exist in the database."""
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

    normalized_real = {t.lower() for t in real_tables}
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    used = {t.name.lower() for t in tree.find_all(exp.Table)} - cte_names
    unknown = used - normalized_real
    if unknown:
        return False, f"Unknown table(s): {', '.join(sorted(unknown))}"

    return True, ""


def execute_sql(sql, db_path):
    """Validates the query AST and executes it on a read-only SQLite connection."""
    uri = f"{Path(db_path).resolve().as_uri()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        tables = {
            row[0].lower()
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        ok, reason = validate_sql(sql, tables)
        if not ok:
            raise SafetyViolationError(reason)
        return connection.execute(sql).fetchall()
    finally:
        connection.close()