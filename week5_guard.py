"""Week 5：執行紀錄與邊界——四個固定測試，不呼叫模型，也不需要金鑰。

依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」Week 5 第 1、2 節。
https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）
與講義的差別：練習目錄由 data 改為 workspace，和 harness.py 共用。
"""

import json
from pathlib import Path

import requests

from week4_multi_tools import dispatch, fail, ok

ROOT = (Path(__file__).parent / "workspace").resolve()


def guarded(name, arguments, dry_run=False):
    try:
        args = json.loads(arguments)
    except (ValueError, TypeError):
        return fail(name, "bad_arguments_json", "expected JSON")
    if name == "http_get":
        if args != {"url": "https://example.com/"}:
            return fail(name, "denied", "URL not allowed")
        if dry_run:
            return ok(name, {"preview": True})
        try:
            resp = requests.get(args["url"], timeout=10, allow_redirects=False)
        except requests.Timeout:
            return fail(name, "timeout", "GET timed out")
        except requests.RequestException:
            return fail(name, "connection_error", "GET failed")
        return ok(name, {"status_code": resp.status_code,
                         "body_summary": resp.text[:120]})
    if name != "read_file":
        return fail(name, "denied", "tool not allowed")
    try:
        path = args["path"]
        if not isinstance(path, str) or set(args) != {"path"}:
            raise ValueError
        target = (ROOT / path).resolve()
        target.relative_to(ROOT)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError):
        return fail(name, "denied", "invalid arguments or outside data")
    if target.suffix != ".txt":
        return fail(name, "denied", "only .txt files")
    if dry_run:
        return ok(name, {"preview": True})
    return dispatch(name, json.dumps({"path": str(target)}))


def record(stream, step, event, **fields):
    print(json.dumps(dict(step=step, event=event, **fields)), file=stream)


if __name__ == "__main__":
    cases = [("notes.txt", False), ("../notes.txt", False),
             ("notes.txt", True), ("missing.txt", False)]
    with open("trace.jsonl", "w", encoding="utf-8") as stream:
        for step, (path, preview) in enumerate(cases, 1):
            result = guarded("read_file", json.dumps({"path": path}), preview)
            outcome = "preview" if preview else "read"
            if not result["ok"]:
                outcome = result["error"]["type"]
            record(stream, step, "tool", tool="read_file",
                   path=path, outcome=outcome)
