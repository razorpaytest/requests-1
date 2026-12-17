import os
import shlex
import sqlite3
import subprocess


def find_user(db_path, name):
    conn = sqlite3.connect(db_path)
    return conn.execute("SELECT * FROM users WHERE name = ?", (name,)).fetchall()


def run(cmd):
    """Run a command without a shell; a string is split into argv first."""
    args = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
    return subprocess.check_output(args)


API_TOKEN = os.environ["E2E_API_TOKEN"]
