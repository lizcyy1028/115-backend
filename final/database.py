"""資料庫：用 SQLite 存使用者、任務，以及每個任務的執行紀錄。

users   一列是一個使用者，只存密碼的雜湊。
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
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,  -- Alice 和 alice 視為同一人
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user',         -- user 或 admin
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    request_id  TEXT NOT NULL,      -- 送出這個任務的請求，用來對照 log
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


def init_schema():
    with connect() as db:
        db.executescript(SCHEMA)


def init():
    """服務啟動時：建立資料表，並把上次關機時沒跑完的任務標成失敗。"""
    init_schema()
    with connect() as db:
        db.execute(
            "UPDATE runs SET status = 'failed', stop_reason = 'server_restarted', finished_at = ?"
            " WHERE status IN ('queued', 'running')",
            (now(),),
        )


def create_user(username, password_hash):
    """建立一般使用者；帳號已經有人用就回傳 None。"""
    try:
        with connect() as db:
            return db.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, password_hash, now()),
            ).lastrowid
    except sqlite3.IntegrityError:  # 由 UNIQUE 把關，同時註冊也不會重複
        return None


def find_user(username):
    with connect() as db:
        return db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def get_user(user_id):
    with connect() as db:
        return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def make_admin(username):
    with connect() as db:
        cursor = db.execute("UPDATE users SET role = 'admin' WHERE username = ?", (username,))
        return cursor.rowcount == 1


def create_run(user_id, request_id, task, dry_run):
    # 一律用 ? 帶入資料，不自己拼 SQL 字串，避免 SQL injection
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO runs (user_id, request_id, task, dry_run, status, created_at)"
            " VALUES (?, ?, ?, ?, 'queued', ?)",
            (user_id, request_id, task, dry_run, now()),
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


# 查任務時一併取出擁有者的帳號
SELECT_RUNS = "SELECT runs.*, users.username FROM runs JOIN users ON users.id = runs.user_id"


def list_runs(user_id=None, limit=50):
    """某個使用者的任務；不指定 user_id 就是所有人的。"""
    with connect() as db:
        rows = db.execute(
            f"{SELECT_RUNS} WHERE ? IS NULL OR user_id = ? ORDER BY runs.id DESC LIMIT ?",
            (user_id, user_id, limit),
        ).fetchall()
    return [to_run(row) for row in rows]


def get_run(run_id):
    """回傳任務與它的每一筆紀錄；找不到就回傳 None。"""
    with connect() as db:
        row = db.execute(f"{SELECT_RUNS} WHERE runs.id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        events = db.execute(
            "SELECT time, step, event, data FROM events WHERE run_id = ? ORDER BY id", (run_id,)
        ).fetchall()
    return {
        **to_run(row),
        "events": [{**dict(event), "data": json.loads(event["data"])} for event in events],
    }
