

import json
from collections import deque
from pathlib import Path
import numpy as np
import ollama
import sqlglot
from sqlglot import exp
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
RELATIONS_PATH = BASE_DIR / "data" / "relations.json"
DATABASE_PATH = BASE_DIR / "data" / "chinook.db"

with open(RELATIONS_PATH, "r", encoding="utf-8") as file:
    relations = json.load(file)

TABLE_DOCS={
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
    "Track": "Track: a single song that can be bought. Each row is one track with its name, album, genre, file format, composer, length in milliseconds, file size in bytes and price. Columns: TrackId, Name (song title), AlbumId, MediaTypeId, GenreId, Composer, Milliseconds (song length), Bytes (file size), UnitPrice (price of the song)."
}

def tables_used(sql):
    tree = sqlglot.parse_one(sql, read="sqlite")
    return {t.name.lower() for t in tree.find_all(exp.Table)}


def embed(texts):
    result = ollama.embed(
        model="nomic-embed-text",
        input=texts
    )

    vectors = np.array(result["embeddings"])

    return vectors / np.linalg.norm(
        vectors, axis=1, keepdims=True
    )
def retrieve_tables(question, k=3):

    names = list(TABLE_DOCS)

    doc_vectors = embed(list(TABLE_DOCS.values()))
    question_vector = embed([question])[0]

    scores = doc_vectors @ question_vector

    ranking = np.argsort(-scores)
    selected = [
    names[i]
    for i in ranking[:k]]

    for i in ranking[:k]:
        print(names[i], round(float(scores[i]), 4))

    return selected

def build_graph(relations):
    graph = {}

    for table, connections in relations.items():

        graph.setdefault(table, [])

        for connected_table, columns in connections.items():

            graph.setdefault(connected_table, [])

            graph[table].append({
                "table": connected_table,
                "from_column": columns["from_column"],
                "to_column": columns["to_column"]
            })

            graph[connected_table].append({
                "table": table,
                "from_column": columns["to_column"],
                "to_column": columns["from_column"]
            })

    return graph


graph = build_graph(relations)


def find_path(start, end, graph,max_depth=5):

    queue = deque([[start]])
    visited = {start}

    while queue:

        path = queue.popleft()
        current = path[-1]

        if current == end:
            return path

        if len(path) - 1 >= max_depth:
            continue

        

        for neighbour in sorted(graph[current], key=lambda x: x["table"]):

            next_table = neighbour["table"]

            if next_table not in visited:
                visited.add(next_table)
                queue.append(path + [next_table])

    return None


def expand_tables(selected_tables, graph):

    expanded = set(selected_tables)

    for i in range(len(selected_tables)):
        for j in range(i + 1, len(selected_tables)):

            start = selected_tables[i]
            end = selected_tables[j]

            path = find_path(start, end, graph)

            if path:
                expanded.update(path)

    return expanded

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

            cursor.execute(
                f'PRAGMA table_info("{table_name}")'
            )

            columns = cursor.fetchall()

            for column in columns:
                column_name = column[1]
                column_type = column[2]

                schema += f"  {column_name} ({column_type})\n"

            cursor.execute(
                f'PRAGMA foreign_key_list("{table_name}")'
            )

            foreign_keys = cursor.fetchall()

            for fk in foreign_keys:
                schema += (
                    f"  FOREIGN KEY: {fk[3]} "
                    f"REFERENCES {fk[2]}({fk[4]})\n"
                )

        return schema

    finally:
        connection.close()


def evaluate_retriever():

    questions = json.load(
        open(
            BASE_DIR / "data" / "chinook_questions.json",
            encoding="utf-8"
        )
    )

    before_hits = 0
    after_hits = 0

    before_total = 0
    after_total = 0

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

        if not needed <= final_lower:
            print(f"\nMissed Q{item['id']}")
            print("Required:", sorted(needed))
            print("Initially retrieved:", sorted(selected_lower))
            print("After BFS:", sorted(final_lower))

    print("\n--- Fixed K=5 Retrieval Evaluation ---")
    print(f"Before BFS Recall: {before_hits}/20")
    print(f"After BFS Recall: {after_hits}/20")
    print(f"Average tables before BFS: {before_total/20:.2f}")
    print(f"Average tables after BFS: {after_total/20:.2f}")


if __name__ == "__main__":
    evaluate_retriever()