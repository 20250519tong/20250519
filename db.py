import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

import config


def now_iso():
    """全站唯一的时间戳来源：ISO 8601 UTC 秒级字符串。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    import os
    conn = sqlite3.connect(current_app.config["DATABASE"])
    with open(current_app.config["SCHEMA_FILE"], encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
