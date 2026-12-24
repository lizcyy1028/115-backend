"""資料庫：用 SQLite 存任務，以及每個任務的執行紀錄。

runs    一列是一個任務。
events  一列是任務裡發生的一件事，內容和 harness.py 的 trace 相同。
"""

import contextlib
import json
import os
import sqlite3
from datetime import datetime

DB_PATH = os.environ.get("APP_DB_PATH", "final/app.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task        TEXT NOT NULL,
    dry_run     INTEGER NOT NULL,
    status      TEXT NOT NULL,      -- queued → running → finished 或 failed
    stop_reason TEXT,
    answer      TEXT,
    created_at  TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    time   TEXT NOT NULL,
    step   INTEGER NOT NULL,
    event  TEXT NOT NULL,
    data   TEXT NOT NULL            -- JSON
);
CREATE INDEX IF NOT EXISTS events_by_run ON events(run_id);
"""


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


@contextlib.contextmanager
def connect():
    """開一條連線；正常結束就 commit，出錯就 rollback，最後一定關閉。"""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row  # 讓每一列可以用欄位名稱取值
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init():
    """建立資料表，並把上次關機時沒跑完的任務標成失敗。"""
    with connect() as db:
        db.executescript(SCHEMA)
        db.execute(
            "UPDATE runs SET status = 'failed', stop_reason = 'server_restarted', finished_at = ?"
            " WHERE status IN ('queued', 'running')",
            (now(),),
        )


def create_run(task, dry_run):
    # 一律用 ? 帶入資料，不自己拼 SQL 字串，避免 SQL injection
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO runs (task, dry_run, status, created_at) VALUES (?, ?, 'queued', ?)",
            (task, dry_run, now()),
        )
        return cursor.lastrowid


def start_run(run_id):
    with connect() as db:
        db.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))


def finish_run(run_id, status, stop_reason, answer):
    with connect() as db:
        db.execute(
            "UPDATE runs SET status = ?, stop_reason = ?, answer = ?, finished_at = ? WHERE id = ?",
            (status, stop_reason, answer, now(), run_id),
        )


def add_event(run_id, step, event, data):
    with connect() as db:
        db.execute(
            "INSERT INTO events (run_id, time, step, event, data) VALUES (?, ?, ?, ?, ?)",
            (run_id, now(), step, event, json.dumps(data)),
        )


def to_run(row):
    return {**dict(row), "dry_run": bool(row["dry_run"])}


def list_runs(limit=50):
    with connect() as db:
        rows = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [to_run(row) for row in rows]


def get_run(run_id):
    """回傳任務與它的每一筆紀錄；找不到就回傳 None。"""
    with connect() as db:
        row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        events = db.execute(
            "SELECT time, step, event, data FROM events WHERE run_id = ? ORDER BY id", (run_id,)
        ).fetchall()
    return {
        **to_run(row),
        "events": [{**dict(event), "data": json.loads(event["data"])} for event in events],
    }
