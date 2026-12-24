"""在背景執行任務：把 Week 6 的 harness.py 接到資料庫與 log。"""

import traceback

import harness
from final import database, logs, safe_http

safe_http.install()
harness.print = lambda *args, **kwargs: None  # 服務改寫 log，不需要終端機版的畫面輸出


class DatabaseTrace:
    """和 harness.Trace 一樣有 write()，但寫進資料庫，所以 harness.py 不用修改。"""

    def __init__(self, run_id, request_id):
        self.run_id = run_id
        self.request_id = request_id
        self.answer = None

    def write(self, step, event, **data):
        database.add_event(self.run_id, step, event, harness.redact(data))
        ids = {"request_id": self.request_id, "run_id": self.run_id, "step": step}
        if event == "tool_result":
            error = data["output"].get("error", {}).get("type")
            logs.write("tool_result", **ids, tool=data["tool"], error=error)
        elif event == "model_response":
            logs.write("model_response", **ids, status=data["status"], seconds=data["seconds"])
            if not data["tool_calls"]:
                # 無法存成 UTF-8 的字元換成 ?，避免寫入資料庫時出錯
                text = harness.redact(data["content"] or "")
                self.answer = text.encode("utf-8", "replace").decode("utf-8")


def execute_run(run_id, request_id, task, dry_run):
    trace = DatabaseTrace(run_id, request_id)
    try:
        database.start_run(run_id)
        reason = harness.run(task, trace, dry_run)
        status = "finished" if reason in ("no_tool_calls", "dry_run") else "failed"
    except Exception:  # 不管發生什麼事，任務都不能永遠停在 running
        reason, status = "crashed", "failed"
        logs.write(
            "error", request_id=request_id, run_id=run_id, traceback=harness.redact(traceback.format_exc())
        )
    database.finish_run(run_id, status, reason, trace.answer)
    logs.write("run_finished", request_id=request_id, run_id=run_id, status=status, reason=reason)
