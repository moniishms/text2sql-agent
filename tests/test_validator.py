from safety.validator import validate_sql

TABLES = {"customer", "invoice", "album", "artists"}


def ok(sql):
    return validate_sql(sql, TABLES)[0]


def test_plain_select():
    assert ok("SELECT COUNT(*) FROM Customer")

def test_join():
    assert ok("SELECT c.FirstName FROM Customer c JOIN Invoice i ON i.CustomerId = c.CustomerId")

def test_with_select():
    assert ok("WITH t AS (SELECT * FROM Invoice) SELECT * FROM t")

def test_drop_blocked():
    assert not ok("DROP TABLE Customer")

def test_delete_blocked():
    assert not ok("DELETE FROM Customer")

def test_update_blocked():
    assert not ok("UPDATE Customer SET Email = 'x'")

def test_insert_blocked():
    assert not ok("INSERT INTO Album (Title) VALUES ('x')")

def test_two_statements_blocked():
    assert not ok("SELECT 1; DELETE FROM Album")

def test_with_delete_blocked():
    assert not ok("WITH t AS (SELECT 1) DELETE FROM Album")

def test_pragma_blocked():
    assert not ok("PRAGMA table_info(Customer)")

def test_attach_blocked():
    assert not ok("ATTACH DATABASE 'other.db' AS other")

def test_empty_blocked():
    assert not ok("   ")

def test_unknown_table_blocked():
    assert not ok("SELECT * FROM Orders")

def test_garbage_blocked():
    assert not ok("hello world")