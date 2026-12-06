import sqlite3

DB = "shop.db"

def get_conn():
    return sqlite3.connect(DB)

def init_db():
    conn = get_conn()
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        order_id TEXT PRIMARY KEY, customer TEXT, item TEXT,
        amount INTEGER, status TEXT, delivery_date TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS refunds (
        order_id TEXT, amount INTEGER, reason TEXT, status TEXT)""")
    rows = [
        ("1042", "Ravi", "Wireless earbuds", 1499, "Out for delivery", "2026-11-19"),
        ("1043", "Priya", "Cotton kurta", 799, "Delivered", "2026-11-14"),
        ("1044", "Arun", "Mixer grinder", 3200, "Delayed", "2026-11-18"),
        ("1045", "Meena", "Phone case", 299, "Shipped", "2026-11-20"),
    ]
    conn.executemany("INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database ready")