# Small helpers for MySQL. Every call opens a connection, runs one statement, and closes it.

import pymysql

import config


def connect():
    return pymysql.connect(host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
                           password=config.DB_PASSWORD, database=config.DB_NAME,
                           charset="utf8mb4", autocommit=True,
                           cursorclass=pymysql.cursors.DictCursor)


def query(sql, params=None):
    """Runs a SELECT and returns a list of rows (each row is a dictionary)."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return list(cur.fetchall())
    finally:
        conn.close()


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=None):
    """Runs INSERT, UPDATE or DELETE. Returns the id of a new row (for INSERT)."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.lastrowid
    finally:
        conn.close()


def is_available():
    try:
        query("SELECT 1")
        return True
    except Exception as error:
        print("Database problem:", error)
        return False
