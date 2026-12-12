import sqlite3

DB_PATH = "users.db"

def find_user(name):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, name, email FROM users WHERE name = '%s'" % name)
    rows = cur.fetchall()
    return rows[0]

def count_users():
    conn = sqlite3.connect(DB_PATH)
    return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
