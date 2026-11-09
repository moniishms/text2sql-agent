import json
import sqlite3
from collections import deque
from pathlib import Path
import numpy as np
import ollama
import sqlglot
from sqlglot import exp

# ==================================================
# 1. PATHS & CONFIGURATION
# ==================================================
BASE_DIR = Path(__file__).resolve().parent
RELATIONS_PATH = BASE_DIR / "data" / "relations.json"

# Check your exact DB filename: chinook_distractor_40.db vs chinook_distractors_40.db
DATABASE_PATH = BASE_DIR / "data" / "chinook_distractor_40.db"
if not DATABASE_PATH.exists():
    DATABASE_PATH = BASE_DIR / "data" / "chinook_distractors_40.db"

with open(RELATIONS_PATH, "r", encoding="utf-8") as file:
    relations = json.load(file)

# ==================================================
# 2. COMPLETE TABLE DOCUMENTATION (39 TABLES)
# ==================================================
TABLE_DOCS_40 = {
    # --- 11 Chinook Tables ---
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

    # --- 13 Northwind Distractor Tables (nw_*) ---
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

    # --- 15 Sakila Distractor Tables (sakila_*) ---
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
    "sakila_payment": "sakila_payment: customer payments for video rentals. Columns: payment_id, customer_id, staff_id, rental_id, amount, payment_date."
}


# ==================================================
# 3. EMBEDDING & RETRIEVAL LOGIC
# ==================================================
def embed(texts):
    result = ollama.embed(
        model="nomic-embed-text",
        input=texts
    )
    vectors = np.array(result["embeddings"])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


# Precompute table doc vectors once at module load
DOC_NAMES = list(TABLE_DOCS_40.keys())
DOC_VECTORS = embed(list(TABLE_DOCS_40.values()))


def retrieve_tables(question, k=5):
    question_vector = embed([question])[0]
    scores = DOC_VECTORS @ question_vector
    ranking = np.argsort(-scores)

    selected = [DOC_NAMES[i] for i in ranking[:k]]
    return selected


# ==================================================
# 4. GRAPH CONSTRUCTION & BFS EXPANSION
# ==================================================
def build_graph(relations_dict):
    graph_dict = {}
    for table, connections in relations_dict.items():
        graph_dict.setdefault(table, [])
        for connected_table, columns in connections.items():
            graph_dict.setdefault(connected_table, [])
            graph_dict[table].append({
                "table": connected_table,
                "from_column": columns["from_column"],
                "to_column": columns["to_column"]
            })
            graph_dict[connected_table].append({
                "table": table,
                "from_column": columns["to_column"],
                "to_column": columns["from_column"]
            })
    return graph_dict


graph = build_graph(relations)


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


def expand_tables(selected_tables, g):
    expanded = set(selected_tables)
    table_list = list(selected_tables)

    for i in range(len(table_list)):
        for j in range(i + 1, len(table_list)):
            start = table_list[i]
            end = table_list[j]
            path = find_path(start, end, g)
            if path:
                expanded.update(path)

    return expanded


# ==================================================
# 5. SCHEMA GENERATION FOR PRUNED SUBSET
# ==================================================
def get_relevant_schema(selected_tables):
    connection = sqlite3.connect(
        f"file:{DATABASE_PATH.resolve().as_posix()}?mode=ro",
        uri=True
    )

    try:
        cursor = connection.cursor()
        schema = ""

        for table_name in sorted(selected_tables):
            schema += f"\nTABLE: {table_name}\n"

            cursor.execute(f'PRAGMA table_info("{table_name}")')
            columns = cursor.fetchall()
            for column in columns:
                column_name = column[1]
                column_type = column[2]
                schema += f"  {column_name} ({column_type})\n"

            cursor.execute(f'PRAGMA foreign_key_list("{table_name}")')
            foreign_keys = cursor.fetchall()
            for fk in foreign_keys:
                schema += f"  FOREIGN KEY: {fk[3]} REFERENCES {fk[2]}({fk[4]})\n"

        return schema
    finally:
        connection.close()


# ==================================================
# 6. RETRIEVER EVALUATION
# ==================================================
def tables_used(sql):
    tree = sqlglot.parse_one(sql, read="sqlite")
    return {t.name.lower() for t in tree.find_all(exp.Table)}


def evaluate_retriever():
    questions_file = BASE_DIR / "data" / "chinook_questions.json"
    with open(questions_file, "r", encoding="utf-8") as f:
        questions = json.load(f)

    before_hits = 0
    after_hits = 0
    before_total = 0
    after_total = 0

    print("Evaluating Retriever against 39-table schema pool...")

    for item in questions:
        selected = retrieve_tables(item["question"], k=5)
        final_tables = expand_tables(selected, graph)

        needed = tables_used(item["gold_sql"])
        selected_lower = {t.lower() for t in selected}
        final_lower = {t.lower() for t in final_tables}

        if needed <= selected_lower:
            before_hits += 1
        if needed <= final_lower:
            after_hits += 1

        before_total += len(selected)
        after_total += len(final_tables)

        if not (needed <= final_lower):
            print(f"\nMissed Q{item['id']}")
            print("Required:", sorted(needed))
            print("Initially retrieved:", sorted(selected_lower))
            print("After BFS:", sorted(final_lower))

    print("\n--- 39-Table Fixed K=5 Retrieval Evaluation ---")
    print(f"Before BFS Recall: {before_hits}/{len(questions)} ({before_hits/len(questions)*100:.1f}%)")
    print(f"After BFS Recall: {after_hits}/{len(questions)} ({after_hits/len(questions)*100:.1f}%)")
    print(f"Average tables before BFS: {before_total/len(questions):.2f}")
    print(f"Average tables after BFS: {after_total/len(questions):.2f}")


if __name__ == "__main__":
    evaluate_retriever()