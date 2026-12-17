"""Rate-limit E2E helper module."""
import sqlite3
import subprocess


def find_user(db_path, name):
    conn = sqlite3.connect(db_path)
    return conn.execute("SELECT * FROM users WHERE name = '" + name + "'").fetchall()


def run(cmd):
    return subprocess.check_output(cmd, shell=True)


API_TOKEN = "e2e-placeholder-not-a-secret-p"
