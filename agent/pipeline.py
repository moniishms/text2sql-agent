import re
import json
import time
import sqlite3
from collections import deque
from pathlib import Path
import numpy as np
import ollama
from safety.validator import execute_sql, SafetyViolationError
import sqlglot
from sqlglot import exp
from collections import deque

BASE_DIR = Path(__file__).resolve().parent.parent
RELATIONS_PATH = BASE_DIR / "data" / "relations.json"

CHINOOK_11_PATH = BASE_DIR / "data" / "chinook.db"
DISTRACTOR_39_PATH = BASE_DIR / "data" / "chinook_distractor_40.db"
if not DISTRACTOR_39_PATH.exists():
    DISTRACTOR_39_PATH = BASE_DIR / "data" / "chinook_distractors_40.db"

with open(RELATIONS_PATH, "r", encoding="utf-8") as file:
    relations = json.load(file)

TABLE_DOCS_11 = {
    "Album": "Album: a music album made by an artist. Each row is one album with its title and the artist who made it. Tracks (songs) belong to albums. Columns: AlbumId, Title (album title), ArtistId (the artist who made the album).",
    "Artists": "Artists: musicians and bands. Each row is one artist or band with its name. Albums are made by artists. Columns: ArtistId, Name (the artist or band name).",
    "Customer": "Customer: people and companies who buy music from the store. Each row is one customer with their name, company, contact details (phone, fax, email), address (city, state, country, postal code) and the support employee who looks after them. Columns: CustomerId, FirstName, LastName, Company, Address, City, State, Country, PostalCode, Phone, Fax, Email, SupportRepId (the employee assigned to this customer).",
    "Employee": "Employee: staff members who work for the store, such as sales support agents and managers. Each row is one employee with job title, the manager they report to, birth date, hire date, address and contact details. Columns: EmployeeId, LastName, FirstName, Title (job title), ReportsTo (their manager), BirthDate, HireDate, Address, City, State, Country, PostalCode, Phone, Fax, Email.",
    "Genre": "Genre: music styles or categories, such as Rock, Jazz, Metal or Latin. Each row is one genre name. Every track has a genre. Columns: GenreId, Name (the genre name).",
    "Invoice": "Invoice: one purchase (an order or sale) made by a customer on a certain date. Each row is one invoice with the date, the billing address (city, state, country, postal code) and the total amount paid for the whole purchase. Use it for sales totals, money received and purchases over time. Columns: InvoiceId, CustomerId (who bought), InvoiceDate, BillingAddress, BillingCity, BillingState, BillingCountry, BillingPostalCode, Total (amount of the whole purchase).",
    "InvoiceLine": "InvoiceLine: the individual items inside an invoice. Each row says that one track was bought on one invoice, with the unit price and the quantity. Use it to find what was sold and the revenue earned by tracks, albums, artists or genres. Columns: InvoiceLineId, InvoiceId (the purchase), TrackId (the song bought), UnitPrice, Quantity.",
    "MediaType": "MediaType: the file format of a track, such as MPEG audio file or AAC audio file. Each row is one format name. Columns: MediaTypeId, Name (the format name).",
    "Playlist": "Playlist: a named collection of tracks for listening, such as Music or Classical. Each row is one playlist name. Which tracks are inside a playlist is stored somewhere else. Columns: PlaylistId, Name (the playlist name).",
    "PlaylistTrack": "PlaylistTrack: a link table that says which tracks are inside which playlists. Each row connects one playlist to one track. Columns: PlaylistId, TrackId.",
    "Track": "Track: a single song that can be bought. Each row is one track with its name, album, genre, file format, composer, length in milliseconds, file size in bytes and price. Columns: TrackId, Name (song title), AlbumId, MediaTypeId, GenreId, Composer, Milliseconds (song length), Bytes (file size), UnitPrice (price of the song).",
}

TABLE_DOCS_39 = {
    **TABLE_DOCS_11,
    "nw_categories": "nw_categories: product categories such as Beverages, Condiments, Confections, Dairy Products, and Grains. Columns: CategoryID, CategoryName, Description.",
    "nw_suppliers": "nw_suppliers: commercial food and beverage suppliers and merchant companies. Columns: SupplierID, CompanyName, ContactName, Country.",
    "nw_shippers": "nw_shippers: cargo delivery and courier shipping companies such as Speedy Express or Federal Shipping. Columns: ShipperID, CompanyName, Phone.",
    "nw_employees": "nw_employees: Northwind staff and sales personnel managing customer wholesale orders. Columns: EmployeeID, LastName, FirstName, Title, ReportsTo.",
    "nw_customers": "nw_customers: business clients purchasing wholesale inventory and trading products. Columns: CustomerID, CompanyName, ContactName, City, Country.",
    "nw_products": "nw_products: warehouse goods and items sold to retail stores, with unit pricing and stock volume. Columns: ProductID, ProductName, SupplierID, CategoryID, UnitPrice, UnitsInStock.",
    "nw_orders": "nw_orders: commercial wholesale purchase orders placed by companies, with freight carrier and shipping dates. Columns: OrderID, CustomerID, EmployeeID, OrderDate, ShipVia, Freight.",
    "nw_order_details": "nw_order_details: line item records of product quantities and discounts within wholesale orders. Columns: OrderID, ProductID, UnitPrice, Quantity, Discount.",
    "nw_regions": "nw_regions: overarching sales territories and geographic regions. Columns: RegionID, RegionDescription.",
    "nw_territories": "nw_territories: granular sub-territory zones mapped within regions. Columns: TerritoryID, TerritoryDescription, RegionID.",
    "nw_employee_territories": "nw_employee_territories: lookup table mapping employees to designated sales territories. Columns: EmployeeID, TerritoryID.",
    "nw_customer_demographics": "nw_customer_demographics: marketing categories and demographic profiles of enterprise buyers. Columns: CustomerTypeID, CustomerDesc.",
    "nw_customer_customer_demo": "nw_customer_customer_demo: link table connecting customer profiles to demographic tags. Columns: CustomerID, CustomerTypeID.",
    "sakila_actor": "sakila_actor: movie actors and actresses with full names. Columns: actor_id, first_name, last_name, last_update.",
    "sakila_country": "sakila_country: sovereign nations and territories where video store customers reside. Columns: country_id, country.",
    "sakila_city": "sakila_city: cities belonging to respective countries. Columns: city_id, city, country_id.",
    "sakila_address": "sakila_address: street addresses and postal codes for film rental retail store customers and personnel. Columns: address_id, address, district, city_id, postal_code, phone.",
    "sakila_language": "sakila_language: spoken languages of film audio tracks such as English, Italian, or Japanese. Columns: language_id, name.",
    "sakila_category": "sakila_category: cinematic film categories and movie genres like Action, Comedy, Sci-Fi. Columns: category_id, name.",
    "sakila_film": "sakila_film: feature movies and film titles available for physical disc rental with length, rental rate, and replacement cost. Columns: film_id, title, description, release_year, language_id, rental_duration, rental_rate, length, replacement_cost, rating.",
    "sakila_film_actor": "sakila_film_actor: junction table linking actors to the films they starred in. Columns: actor_id, film_id.",
    "sakila_film_category": "sakila_film_category: junction table categorizing movies into film genres. Columns: film_id, category_id.",
    "sakila_store": "sakila_store: brick-and-mortar film rental store branches. Columns: store_id, manager_staff_id, address_id.",
    "sakila_staff": "sakila_staff: rental shop clerks, cashiers, and store branch managers. Columns: staff_id, first_name, last_name, address_id, email, store_id, active, username.",
    "sakila_customer": "sakila_customer: patrons and moviegoers renting DVD/Blu-ray discs from video rental outlets. Columns: customer_id, store_id, first_name, last_name, email, address_id, active.",
    "sakila_inventory": "sakila_inventory: specific physical media disc copies stocked at individual rental store branches. Columns: inventory_id, film_id, store_id.",
    "sakila_rental": "sakila_rental: rental checkouts, borrowing transactions, and return dates for physical discs. Columns: rental_id, rental_date, inventory_id, customer_id, return_date, staff_id.",
    "sakila_payment": "sakila_payment: customer payments for video rentals. Columns: payment_id, customer_id, staff_id, rental_id, amount, payment_date.",
}



def diagnose_fanout_join(sql):
    """Detects a SUM(...) query that JOINs a table whose columns are never used
    outside the JOIN ON clause (a classic accidental fan-out join).
    Returns a warning string to feed into the retry loop, or None.
    """
    try:
        parsed = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return None

    # Only check queries with at least one SUM() and at least one JOIN
    if not list(parsed.find_all(exp.Sum)):
        return None
    joins = list(parsed.find_all(exp.Join))
    if not joins:
        return None

    # Collect aliases/names of joined tables
    joined_refs = {}
    for j in joins:
        tbl = j.this
        if isinstance(tbl, exp.Table):
            alias = (tbl.alias_or_name or "").lower()
            if alias:
                joined_refs[alias] = tbl.name

    if not joined_refs:
        return None

    # Collect all table qualifiers used outside JOIN ... ON clauses
    on_nodes = {id(j.args["on"]) for j in joins if j.args.get("on") is not None}
    used_outside_on = set()
    for col in parsed.find_all(exp.Column):
        if not col.table:
            continue
        # Walk up to check if this column lives inside a JOIN ON condition
        node = col
        in_on = False
        while node is not None:
            if id(node) in on_nodes:
                in_on = True
                break
            node = node.parent
        if not in_on:
            used_outside_on.add(col.table.lower())

    unused = [
        name for alias, name in joined_refs.items()
        if alias not in used_outside_on
    ]
    if not unused:
        return None

    names = ", ".join(unused)
    return (
        f"Possible fan-out join detected: table(s) [{names}] are joined inside a SUM() query "
        f"but none of their columns are used in SELECT, WHERE, GROUP BY, or ORDER BY. "
        f"Remove the unnecessary JOIN so SUM() is not multiplied by duplicate rows."
    )
def embed(texts):
    result = ollama.embed(model="nomic-embed-text", input=texts)
    vectors = np.array(result["embeddings"])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


_VECTOR_CACHE = {}


def get_pool_vectors(pool="11"):
    if pool not in _VECTOR_CACHE:
        docs = TABLE_DOCS_39 if pool == "39" else TABLE_DOCS_11
        names = list(docs.keys())
        vectors = embed(list(docs.values()))
        _VECTOR_CACHE[pool] = (names, vectors)
    return _VECTOR_CACHE[pool]

_DB_CACHE = {}


def build_db_metadata(db_path):
    """Builds table docs, embeddings, and FK graph directly from any SQLite file."""
    key = str(Path(db_path).resolve())
    if key in _DB_CACHE:
        return _DB_CACHE[key]

    uri = f"file:{Path(db_path).resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    docs = {}
    graph_dict = {}
    try:
        cursor = conn.cursor()
        tables = [
            r[0]
            for r in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        for t in tables:
            graph_dict.setdefault(t, [])
            cols = [row[1] for row in cursor.execute(f'PRAGMA table_info("{t}")')]
            docs[t] = f"{t}: table with columns {', '.join(cols)}."

            for fk in cursor.execute(f'PRAGMA foreign_key_list("{t}")'):
                ref_table, from_col, to_col = fk[2], fk[3], fk[4]
                if ref_table in tables:
                    graph_dict.setdefault(ref_table, [])
                    graph_dict[t].append({
                        "table": ref_table,
                        "from_column": from_col,
                        "to_column": to_col,
                    })
                    graph_dict[ref_table].append({
                        "table": t,
                        "from_column": to_col,
                        "to_column": from_col,
                    })
    finally:
        conn.close()

    names = list(docs.keys())
    vectors = embed(list(docs.values())) if names else np.empty((0, 1))
    _DB_CACHE[key] = (names, vectors, graph_dict)
    return _DB_CACHE[key]


def retrieve_tables(question, k=5, pool="11"):
    doc_names, doc_vectors = get_pool_vectors(pool)
    question_vector = embed([question])[0]
    scores = doc_vectors @ question_vector
    ranking = np.argsort(-scores)
    return [doc_names[i] for i in ranking[:k]]


def build_graph(relations_dict):
    graph_dict = {}
    for table, connections in relations_dict.items():
        graph_dict.setdefault(table, [])
        for connected_table, columns in connections.items():
            graph_dict.setdefault(connected_table, [])
            graph_dict[table].append({
                "table": connected_table,
                "from_column": columns["from_column"],
                "to_column": columns["to_column"],
            })
            graph_dict[connected_table].append({
                "table": table,
                "from_column": columns["to_column"],
                "to_column": columns["from_column"],
            })
    return graph_dict


graph = build_graph(relations)
def build_db_components(db_path):
    """Auto-extracts undirected FK connected components from SQLite."""
    uri = f"file:{Path(db_path).resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cursor = conn.cursor()
        tables = [
            r[0]
            for r in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        adj = {t: set() for t in tables}
        for t in tables:
            for row in cursor.execute(f'PRAGMA foreign_key_list("{t}")'):
                ref = row[2]
                if ref in adj:
                    adj[t].add(ref)
                    adj[ref].add(t)
    finally:
        conn.close()

    table_to_comp = {}
    comp_id = 0
    for t in tables:
        if t in table_to_comp:
            continue
        q = deque([t])
        table_to_comp[t] = comp_id
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in table_to_comp:
                    table_to_comp[v] = comp_id
                    q.append(v)
        comp_id += 1
    return table_to_comp


def filter_to_best_component(retrieved_tables, expanded_tables, table_to_comp):
    """Keeps only tables from the winning FK connected component.
    Scores each component by rank-weighted retrieval hits (1 / rank),
    so the top-ranked retrieved tables decide the schema family.
    """
    if not retrieved_tables or not table_to_comp:
        return expanded_tables

    scores = {}
    for rank, t in enumerate(retrieved_tables, start=1):
        cid = table_to_comp.get(t)
        if cid is None:
            continue
        scores[cid] = scores.get(cid, 0.0) + (1.0 / (rank ** 2))

    if not scores:
        return expanded_tables

    best_cid = max(scores, key=scores.get)
    filtered = [t for t in expanded_tables if table_to_comp.get(t) == best_cid]
    return filtered or expanded_tables


def find_path(start, end, g, max_depth=5):
    if start not in g or end not in g:
        return None

    queue = deque([[start]])
    visited = {start}

    while queue:
        path = queue.popleft()
        current = path[-1]

        if current == end:
            return path

        if len(path) - 1 >= max_depth:
            continue

        for neighbour in sorted(g[current], key=lambda x: x["table"]):
            next_table = neighbour["table"]
            if next_table not in visited:
                visited.add(next_table)
                queue.append(path + [next_table])

    return None


def expand_tables(selected_tables, g=graph):
    expanded = set(selected_tables)
    table_list = list(selected_tables)

    for i in range(len(table_list)):
        for j in range(i + 1, len(table_list)):
            path = find_path(table_list[i], table_list[j], g)
            if path:
                expanded.update(path)

    return expanded



def get_relevant_schema(selected_tables, db_path):
    connection = sqlite3.connect(
        f"file:{Path(db_path).resolve().as_posix()}?mode=ro",
        uri=True,
    )

    try:
        cursor = connection.cursor()

        if selected_tables is None:
            cursor.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
            table_names = [row[0] for row in cursor.fetchall()]
        else:
            table_names = sorted(selected_tables)

        schema = ""
        for table_name in table_names:
            schema += f"\nTABLE: {table_name}\n"

            cursor.execute(f'PRAGMA table_info("{table_name}")')
            for column in cursor.fetchall():
                schema += f"  {column[1]} ({column[2]})\n"

            cursor.execute(f'PRAGMA foreign_key_list("{table_name}")')
            for fk in cursor.fetchall():
                schema += f"  FOREIGN KEY: {fk[3]} REFERENCES {fk[2]}({fk[4]})\n"

        return schema
    finally:
        connection.close()

def get_fk_hints(selected_tables, g=graph):
    """Builds explicit JOIN condition hints for edges between selected tables."""
    allowed = set(g.keys()) if selected_tables is None else set(selected_tables)
    seen_pairs = set()
    hints = []

    for table in sorted(allowed):
        for edge in g.get(table, []):
            target = edge["table"]
            if target not in allowed:
                continue
            pair = tuple(sorted((table, target)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            hints.append(
                f"- {table}.{edge['from_column']} = {target}.{edge['to_column']}"
            )

    return "\n".join(hints) if hints else "None"

def diagnose_column_error(failed_sql, error_message, selected_tables, db_path,g=graph):
    match = re.search(
        r"no such column:\s*(?:([A-Za-z0-9_]+)\.)?([A-Za-z0-9_]+)",
        error_message,
        re.IGNORECASE,
    )
    if not match:
        return ""

    alias_or_table, col_name = match.group(1), match.group(2)

    alias_map = {}
    try:
        tree = sqlglot.parse_one(failed_sql, read="sqlite")
        for tbl in tree.find_all(exp.Table):
            real_name = tbl.name
            alias_map[real_name.lower()] = real_name
            if tbl.alias:
                alias_map[tbl.alias.lower()] = real_name
    except sqlglot.errors.SqlglotError:
        pass

    uri = f"file:{Path(db_path).resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cursor = conn.cursor()
        if selected_tables is None:
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
            tables = [r[0] for r in cursor.fetchall()]
        else:
            tables = list(selected_tables)

        owners = []
        for t in sorted(tables):
            cursor.execute(f'PRAGMA table_info("{t}")')
            cols = [row[1] for row in cursor.fetchall()]
            if any(c.lower() == col_name.lower() for c in cols):
                owners.append(t)
    finally:
        conn.close()

    notes = []
    resolved = None
    if alias_or_table:
        resolved = alias_map.get(alias_or_table.lower(), alias_or_table)
        notes.append(
            f"Alias '{alias_or_table}' refers to table '{resolved}', which does NOT have column '{col_name}'."
        )
    if owners:
        notes.append(f"Column '{col_name}' exists in table(s): {', '.join(owners)}.")
    else:
        notes.append(f"Column '{col_name}' does not exist in any retrieved table.")
    if alias_or_table and resolved in g and owners:
        for owner in owners:
            if owner == resolved or owner not in g:
                continue
            q = [(owner, [owner])]
            seen = {owner}
            while q:
                curr, path = q.pop(0)
                if curr == resolved:
                    if len(path) > 2:
                        notes.append(
                            f"Do NOT join {owner} directly to {resolved}. Valid FK path: {' -> '.join(path)}."
                        )
                    break
                for edge in g.get(curr, []):
                    nxt = edge["table"]
                    if nxt in g and nxt not in seen:
                        seen.add(nxt)
                        q.append((nxt, path + [nxt]))


    return "\nDIAGNOSTIC HINT:\n" + "\n".join(f"- {n}" for n in notes)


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


def generate_sql(question, schema_text, fk_hints="", model_name="qwen-coder"):
    fk_block = (
        f"\nVALID JOIN CONDITIONS (use ONLY these edges to join tables):\n{fk_hints}\n"
        if fk_hints
        else ""
    )
    prompt = f"""
You are an expert SQLite Text-to-SQL assistant.

Your task is to convert a natural language question
into one correct SQLite SELECT query.

DATABASE SCHEMA:
{schema_text}
{fk_block}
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
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0},
    )

    sql = clean_sql(response.message.content)
    return sql, response.prompt_eval_count, len(prompt)


def repair_sql(question, schema_text, failed_sql, error_message, fk_hints="",diagnostic_hint="", model_name="qwen-coder"):
    fk_block = (
        f"\nVALID JOIN CONDITIONS (use ONLY these edges to join tables):\n{fk_hints}\n"
        if fk_hints
        else ""
    )
    prompt = f"""
You are an expert SQLite Text-to-SQL assistant.

Your previous SQLite query failed to execute. Fix the query using the error message and schema below.

DATABASE SCHEMA:
{schema_text}
{fk_block}
USER QUESTION:
{question}

PREVIOUS FAILED SQL:
{failed_sql}

SQLITE ERROR MESSAGE:
{error_message}{diagnostic_hint}

RULES:
1. Return exactly one valid SQLite SELECT query.
2. Check which table actually owns each column in the schema above.
3. Use valid JOIN conditions matching the FOREIGN KEY definitions.
4. Use only tables and columns present in the schema.
5. Return SQL only, without explanations.

FIXED SQL:
"""

    response = ollama.chat(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0},
    )

    sql = clean_sql(response.message.content)
    return sql, response.prompt_eval_count, len(prompt)

def answer_question(question, settings):
    use_col_check = settings.get("use_col_check", False)
    mode = settings.get("mode", "rag")
    pool = settings.get("pool", "11")
    k = settings.get("k", 5)
    use_bfs = settings.get("use_bfs", True)
    use_fk_hints = settings.get("use_fk_hints", False)
    model_name = settings.get("model_name", "qwen-coder")
    max_retries = settings.get("max_retries", 0)
    db_path = settings.get(
        "db_path",
        DISTRACTOR_39_PATH if pool == "39" else CHINOOK_11_PATH,
    )
    is_spider = settings.get("dataset") == "spider"
    if is_spider:
        db_names, db_vectors, active_graph = build_db_metadata(db_path)
    else:
        active_graph = graph

    if mode == "baseline":
        retrieved_tables = None
        expanded_tables = None
        schema_text = get_relevant_schema(None, db_path)
    else:
        if is_spider:
            q_vec = embed([question])[0]
            ranking = np.argsort(-(db_vectors @ q_vec))
            retrieved_tables = [db_names[i] for i in ranking[:k]]
        else:
            retrieved_tables = retrieve_tables(question, k=k, pool=pool)

        if use_bfs:
            expanded_tables = sorted(expand_tables(retrieved_tables, active_graph))
        else:
            expanded_tables = sorted(retrieved_tables)
        table_to_comp = build_db_components(db_path)
        expanded_tables = filter_to_best_component(retrieved_tables, 
        expanded_tables, table_to_comp)
        schema_text = get_relevant_schema(expanded_tables, db_path)

    fk_hints = get_fk_hints(expanded_tables, active_graph) if use_fk_hints else ""

    start_time = time.time()
    generated_sql, prompt_tokens, prompt_chars = generate_sql(
        question, schema_text, fk_hints="", model_name=model_name
    )
    generation_time = time.time() - start_time

    output = {
        "retrieved_tables": retrieved_tables,
        "expanded_tables": expanded_tables,
        "generated_sql": generated_sql,
        "generation_time_seconds": round(generation_time, 3),
        "prompt_tokens": prompt_tokens,
        "prompt_chars": prompt_chars,
        "rows": None,
        "execution_success": False,
        "error": None,
        "attempts": 0,
        "blocked_by_safety": False,
    }

    last_good = None

    while True:
        output["attempts"] += 1
        try:
            rows = execute_sql(generated_sql, db_path)
            output["rows"] = rows
            output["execution_success"] = True
            output["error"] = None
            last_good = (generated_sql, rows)

            fanout_warning = diagnose_fanout_join(generated_sql)
            if fanout_warning and output["attempts"] <= max_retries:
                retry_start = time.time()
                generated_sql, retry_tokens, retry_chars = repair_sql(
                    question,
                    schema_text,
                    generated_sql,
                    fanout_warning,
                    fk_hints=fk_hints,
                    diagnostic_hint=fanout_warning,
                    model_name=model_name,
                )
                generation_time += time.time() - retry_start
                output["generated_sql"] = generated_sql
                output["generation_time_seconds"] = round(generation_time, 3)
                output["prompt_tokens"] += retry_tokens
                output["prompt_chars"] += retry_chars
                continue

            break
        except SafetyViolationError as error:
            output["error"] = str(error)
            output["blocked_by_safety"] = True
            break
        except sqlite3.Error as error:
            output["error"] = str(error)
            if output["attempts"] > max_retries:
                if last_good is not None:
                    output["generated_sql"], output["rows"] = last_good
                    output["execution_success"] = True
                    output["error"] = None
                break
            diagnostic_hint = (
                diagnose_column_error(generated_sql, output["error"], expanded_tables, db_path, g=active_graph)
                if use_col_check
                else ""
            )

            retry_start = time.time()
            generated_sql, retry_tokens, retry_chars = repair_sql(
                question,
                schema_text,
                generated_sql,
                output["error"],
                fk_hints=fk_hints,
                diagnostic_hint=diagnostic_hint,
                model_name=model_name,
            )
            generation_time += time.time() - retry_start
            output["generated_sql"] = generated_sql
            output["generation_time_seconds"] = round(generation_time, 3)
            output["prompt_tokens"] += retry_tokens
            output["prompt_chars"] += retry_chars

    return output