import shutil
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SRC_DB = BASE_DIR / "data" / "chinook.db"
DEST_DB = BASE_DIR / "data" / "chinook_distractors_40.db"


def setup_distractor_database():
    # 1. Start from Chinook base
    print(f"Copying {SRC_DB.name} -> {DEST_DB.name}...")
    shutil.copyfile(SRC_DB, DEST_DB)

    conn = sqlite3.connect(DEST_DB)
    cur = conn.cursor()

    # 2. Add Northwind Distractor Schema (13 tables)
    northwind_ddl = """
    CREATE TABLE IF NOT EXISTS nw_categories (
        CategoryID INTEGER PRIMARY KEY,
        CategoryName TEXT,
        Description TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_suppliers (
        SupplierID INTEGER PRIMARY KEY,
        CompanyName TEXT,
        ContactName TEXT,
        Country TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_shippers (
        ShipperID INTEGER PRIMARY KEY,
        CompanyName TEXT,
        Phone TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_employees (
        EmployeeID INTEGER PRIMARY KEY,
        LastName TEXT,
        FirstName TEXT,
        Title TEXT,
        ReportsTo INTEGER,
        FOREIGN KEY (ReportsTo) REFERENCES nw_employees(EmployeeID)
    );

    CREATE TABLE IF NOT EXISTS nw_customers (
        CustomerID TEXT PRIMARY KEY,
        CompanyName TEXT,
        ContactName TEXT,
        City TEXT,
        Country TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_products (
        ProductID INTEGER PRIMARY KEY,
        ProductName TEXT,
        SupplierID INTEGER,
        CategoryID INTEGER,
        UnitPrice REAL,
        UnitsInStock INTEGER,
        FOREIGN KEY (SupplierID) REFERENCES nw_suppliers(SupplierID),
        FOREIGN KEY (CategoryID) REFERENCES nw_categories(CategoryID)
    );

    CREATE TABLE IF NOT EXISTS nw_orders (
        OrderID INTEGER PRIMARY KEY,
        CustomerID TEXT,
        EmployeeID INTEGER,
        OrderDate TEXT,
        ShipVia INTEGER,
        Freight REAL,
        FOREIGN KEY (CustomerID) REFERENCES nw_customers(CustomerID),
        FOREIGN KEY (EmployeeID) REFERENCES nw_employees(EmployeeID),
        FOREIGN KEY (ShipVia) REFERENCES nw_shippers(ShipperID)
    );

    CREATE TABLE IF NOT EXISTS nw_order_details (
        OrderID INTEGER,
        ProductID INTEGER,
        UnitPrice REAL,
        Quantity INTEGER,
        Discount REAL,
        PRIMARY KEY (OrderID, ProductID),
        FOREIGN KEY (OrderID) REFERENCES nw_orders(OrderID),
        FOREIGN KEY (ProductID) REFERENCES nw_products(ProductID)
    );

    CREATE TABLE IF NOT EXISTS nw_regions (
        RegionID INTEGER PRIMARY KEY,
        RegionDescription TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_territories (
        TerritoryID TEXT PRIMARY KEY,
        TerritoryDescription TEXT,
        RegionID INTEGER,
        FOREIGN KEY (RegionID) REFERENCES nw_regions(RegionID)
    );

    CREATE TABLE IF NOT EXISTS nw_employee_territories (
        EmployeeID INTEGER,
        TerritoryID TEXT,
        PRIMARY KEY (EmployeeID, TerritoryID),
        FOREIGN KEY (EmployeeID) REFERENCES nw_employees(EmployeeID),
        FOREIGN KEY (TerritoryID) REFERENCES nw_territories(TerritoryID)
    );

    CREATE TABLE IF NOT EXISTS nw_customer_demographics (
        CustomerTypeID TEXT PRIMARY KEY,
        CustomerDesc TEXT
    );

    CREATE TABLE IF NOT EXISTS nw_customer_customer_demo (
        CustomerID TEXT,
        CustomerTypeID TEXT,
        PRIMARY KEY (CustomerID, CustomerTypeID),
        FOREIGN KEY (CustomerID) REFERENCES nw_customers(CustomerID),
        FOREIGN KEY (CustomerTypeID) REFERENCES nw_customer_demographics(CustomerTypeID)
    );
    """

    # 3. Add Sakila Distractor Schema (16 tables)
    sakila_ddl = """
    CREATE TABLE IF NOT EXISTS sakila_actor (
        actor_id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        last_update TEXT
    );

    CREATE TABLE IF NOT EXISTS sakila_country (
        country_id INTEGER PRIMARY KEY,
        country TEXT
    );

    CREATE TABLE IF NOT EXISTS sakila_city (
        city_id INTEGER PRIMARY KEY,
        city TEXT,
        country_id INTEGER,
        FOREIGN KEY (country_id) REFERENCES sakila_country(country_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_address (
        address_id INTEGER PRIMARY KEY,
        address TEXT,
        district TEXT,
        city_id INTEGER,
        postal_code TEXT,
        phone TEXT,
        FOREIGN KEY (city_id) REFERENCES sakila_city(city_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_language (
        language_id INTEGER PRIMARY KEY,
        name TEXT
    );

    CREATE TABLE IF NOT EXISTS sakila_category (
        category_id INTEGER PRIMARY KEY,
        name TEXT
    );

    CREATE TABLE IF NOT EXISTS sakila_film (
        film_id INTEGER PRIMARY KEY,
        title TEXT,
        description TEXT,
        release_year INTEGER,
        language_id INTEGER,
        rental_duration INTEGER,
        rental_rate REAL,
        length INTEGER,
        replacement_cost REAL,
        rating TEXT,
        FOREIGN KEY (language_id) REFERENCES sakila_language(language_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_film_actor (
        actor_id INTEGER,
        film_id INTEGER,
        PRIMARY KEY (actor_id, film_id),
        FOREIGN KEY (actor_id) REFERENCES sakila_actor(actor_id),
        FOREIGN KEY (film_id) REFERENCES sakila_film(film_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_film_category (
        film_id INTEGER,
        category_id INTEGER,
        PRIMARY KEY (film_id, category_id),
        FOREIGN KEY (film_id) REFERENCES sakila_film(film_id),
        FOREIGN KEY (category_id) REFERENCES sakila_category(category_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_store (
        store_id INTEGER PRIMARY KEY,
        manager_staff_id INTEGER,
        address_id INTEGER,
        FOREIGN KEY (address_id) REFERENCES sakila_address(address_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_staff (
        staff_id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        address_id INTEGER,
        email TEXT,
        store_id INTEGER,
        active INTEGER,
        username TEXT,
        FOREIGN KEY (address_id) REFERENCES sakila_address(address_id),
        FOREIGN KEY (store_id) REFERENCES sakila_store(store_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_customer (
        customer_id INTEGER PRIMARY KEY,
        store_id INTEGER,
        first_name TEXT,
        last_name TEXT,
        email TEXT,
        address_id INTEGER,
        active INTEGER,
        FOREIGN KEY (store_id) REFERENCES sakila_store(store_id),
        FOREIGN KEY (address_id) REFERENCES sakila_address(address_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_inventory (
        inventory_id INTEGER PRIMARY KEY,
        film_id INTEGER,
        store_id INTEGER,
        FOREIGN KEY (film_id) REFERENCES sakila_film(film_id),
        FOREIGN KEY (store_id) REFERENCES sakila_store(store_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_rental (
        rental_id INTEGER PRIMARY KEY,
        rental_date TEXT,
        inventory_id INTEGER,
        customer_id INTEGER,
        return_date TEXT,
        staff_id INTEGER,
        FOREIGN KEY (inventory_id) REFERENCES sakila_inventory(inventory_id),
        FOREIGN KEY (customer_id) REFERENCES sakila_customer(customer_id),
        FOREIGN KEY (staff_id) REFERENCES sakila_staff(staff_id)
    );

    CREATE TABLE IF NOT EXISTS sakila_payment (
        payment_id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        staff_id INTEGER,
        rental_id INTEGER,
        amount REAL,
        payment_date TEXT,
        FOREIGN KEY (customer_id) REFERENCES sakila_customer(customer_id),
        FOREIGN KEY (staff_id) REFERENCES sakila_staff(staff_id),
        FOREIGN KEY (rental_id) REFERENCES sakila_rental(rental_id)
    );
    """

    cur.executescript(northwind_ddl)
    cur.executescript(sakila_ddl)
    conn.commit()

    # Verify table counts
    cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    total_tables = cur.fetchone()[0]
    print(f"Database successfully prepared with {total_tables} total tables.")
    conn.close()


if __name__ == "__main__":
    setup_distractor_database()