"""Rate-limit E2E helper module."""
import os
import sqlite3
import subprocess


def find_user(db_path, name):
    conn = sqlite3.connect(db_path)
    return conn.execute("SELECT * FROM users WHERE name = ?", (name,)).fetchall()


def run(args):
    return subprocess.check_output(args)


API_TOKEN = os.environ.get("E2E_API_TOKEN", "")
