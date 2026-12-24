"""在背景執行任務：把 Week 6 的 harness.py 接到資料庫。"""

import logging

import harness
from final import database, safe_http

log = logging.getLogger("uvicorn.error")
safe_http.install()


class DatabaseTrace:
    """和 harness.Trace 一樣有 write()，但寫進資料庫，所以 harness.py 不用修改。"""

    def __init__(self, run_id):
        self.run_id = run_id
        self.answer = None

    def write(self, step, event, **data):
        database.add_event(self.run_id, step, event, harness.redact(data))
        if event == "model_response" and not data["tool_calls"]:
            # 無法存成 UTF-8 的字元換成 ?，避免寫入資料庫時出錯
            text = harness.redact(data["content"] or "")
            self.answer = text.encode("utf-8", "replace").decode("utf-8")


def execute_run(run_id, task, dry_run):
    trace = DatabaseTrace(run_id)
    try:
        database.start_run(run_id)
        reason = harness.run(task, trace, dry_run)
        status = "finished" if reason in ("no_tool_calls", "dry_run") else "failed"
    except Exception:  # 不管發生什麼事，任務都不能永遠停在 running
        log.exception("run %s crashed", run_id)
        reason, status = "crashed", "failed"
    database.finish_run(run_id, status, reason, trace.answer)
