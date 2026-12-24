"""Week 5：執行紀錄與邊界——讓行為可追蹤、可限制。

以 week4_multi_tools.py 為底，加上四件事：trace 檔、環境變數設定、路徑護欄、--dry-run。
依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」。
https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）

用法：
  python week5_trace_guard.py "任務描述"
  python week5_trace_guard.py --dry-run "任務描述"
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

# ---- 1. 設定：全部從環境變數讀，沒設定就用預設值 ----
API_KEY = os.environ.get("NVIDIA_API_KEY", "").strip()
API_URL = os.environ.get("AGENT_API_URL", "https://integrate.api.nvidia.com/v1/chat/completions")
MODEL = os.environ.get("AGENT_MODEL", "minimaxai/minimax-m3.1-flash")
MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "6"))
MODEL_TIMEOUT = float(os.environ.get("AGENT_MODEL_TIMEOUT", "60"))
TOOL_TIMEOUT = float(os.environ.get("AGENT_TOOL_TIMEOUT", "10"))
WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE", "workspace")).resolve()
TRACE_PATH = Path(os.environ.get("AGENT_TRACE_PATH", "trace.jsonl"))


# ---- 2. trace：每發生一件事，就在檔案尾端加一行 JSON ----
RUN_ID = datetime.now().strftime("%Y%m%d-%H%M%S")


def redact(value):
    """把內容裡的 API key 換成 ***；清單和字典就一層一層往裡面找。"""
    if isinstance(value, str) and API_KEY:
        return value.replace(API_KEY, "***")
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


def trace(step, event, **data):
    record = {
        "time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "run_id": RUN_ID,
        "step": step,
        "event": event,
        **redact(data),
    }
    # backslashreplace：遇到無法存成 UTF-8 的字元時改寫成 \udXXX，不讓程式中斷
    with TRACE_PATH.open("a", encoding="utf-8", errors="backslashreplace") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---- 3. 工具與護欄 ----
def http_get(url):
    resp = requests.get(url, timeout=TOOL_TIMEOUT)
    return {"status_code": resp.status_code, "body_summary": resp.text[:120]}


def read_file(path):
    with open(WORKSPACE / path, encoding="utf-8") as handle:
        return {"path": path, "text": handle.read()[:200]}


def guard_path(args):
    """可以執行就回傳 None；要拒絕就回傳原因。"""
    try:
        target = (WORKSPACE / args["path"]).resolve()  # resolve 會把 ../ 和符號連結展開成真正的位置
    except (ValueError, OSError, RuntimeError) as exc:  # 例如路徑含有空字元
        return f"invalid path: {exc}"
    if not target.is_relative_to(WORKSPACE):
        return f"path is outside the workspace: {args['path']}"
    return None


def guard_url(args):
    if not args["url"].startswith(("http://", "https://")):
        return "only http:// and https:// URLs are allowed"
    return None


def make_schema(name, description, field, field_description):
    """兩個工具都只有一個必填的字串欄位，所以共用同一個樣板。"""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {field: {"type": "string", "description": field_description}},
                "required": [field],
            },
        },
    }


TOOLS = {
    "http_get": {
        "schema": make_schema(
            "http_get",
            "Fetch a URL over HTTP GET. Return the status code and a short body summary.",
            "url",
            "Absolute http(s) URL to fetch.",
        ),
        "handler": http_get,
        "guard": guard_url,
    },
    "read_file": {
        "schema": make_schema(
            "read_file",
            "Read a UTF-8 text file from the workspace. Return the first 200 characters.",
            "path",
            "Path to the file, relative to the workspace.",
        ),
        "handler": read_file,
        "guard": guard_path,
    },
}


def ok(tool, result):
    return {"ok": True, "tool": tool, "result": result}


def fail(tool, error_type, message, **extra):
    return {"ok": False, "tool": tool, "error": {"type": error_type, "message": message, **extra}}


def check(name, arguments):
    """執行前的檢查。回傳 (args, None) 表示可以執行，(None, 失敗結果) 表示不行。"""
    tool = TOOLS.get(name)
    if tool is None:
        return None, fail(name, "unknown_tool", f"no tool named {name}", available=sorted(TOOLS))

    try:
        args = json.loads(arguments)
    except (ValueError, TypeError, RecursionError) as exc:
        return None, fail(name, "bad_arguments_json", str(exc), received=str(arguments)[:200])
    if not isinstance(args, dict):
        return None, fail(name, "bad_arguments_json", "arguments must be a JSON object")

    parameters = tool["schema"]["function"]["parameters"]
    missing = [key for key in parameters["required"] if key not in args]
    if missing:
        return None, fail(name, "missing_argument", f"missing: {', '.join(missing)}")
    not_text = [key for key in parameters["required"] if not isinstance(args[key], str)]
    if not_text:
        return None, fail(name, "bad_argument_type", f"must be a string: {', '.join(not_text)}")

    reason = tool["guard"](args)
    if reason:
        return None, fail(name, "permission_denied", reason)
    return args, None


def execute(name, args):
    try:
        return ok(name, TOOLS[name]["handler"](**args))
    except FileNotFoundError:
        return fail(name, "file_not_found", f"no file at {args.get('path')}")
    except requests.Timeout:
        return fail(name, "timeout", f"no answer within {TOOL_TIMEOUT} seconds")
    except requests.RequestException as exc:
        return fail(name, "connection_error", str(exc)[:200])
    except Exception as exc:
        return fail(name, "tool_crashed", f"{type(exc).__name__}: {exc}"[:200])


# ---- 4. 呼叫模型：請求與回應都留下摘要 ----
def call_model(step, messages):
    """成功回傳 assistant 訊息；失敗回傳 None，原因寫在 trace。"""
    trace(
        step,
        "model_request",
        url=API_URL,
        model=MODEL,
        message_count=len(messages),
        last_role=messages[-1]["role"],
    )
    started = time.monotonic()
    try:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": MODEL,
                "messages": messages,
                "tools": [tool["schema"] for tool in TOOLS.values()],
                "max_tokens": 512,
                "temperature": 1,
                "top_p": 0.95,
            },
            timeout=MODEL_TIMEOUT,
        )
    except requests.RequestException as exc:
        trace(step, "model_error", status=None, message=f"{type(exc).__name__}: {exc}"[:200])
        return None

    seconds = round(time.monotonic() - started, 2)
    if not resp.ok:
        trace(step, "model_error", status=resp.status_code, message=resp.text[:200], seconds=seconds)
        return None
    try:
        choice = resp.json()["choices"][0]
        message = dict(choice["message"])
        finish_reason = choice.get("finish_reason")
        tool_calls = [
            {"id": call["id"], "name": call["function"]["name"], "arguments": call["function"]["arguments"]}
            for call in message.get("tool_calls") or []
        ]
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        trace(step, "model_error", status=resp.status_code, message="unexpected response body")
        return None
    trace(
        step,
        "model_response",
        status=resp.status_code,
        seconds=seconds,
        finish_reason=finish_reason,
        tool_calls=tool_calls,
        content=(message.get("content") or "")[:500],
    )
    return message


# ---- 5. 迴圈：和 Week 4 相同，多了 trace 與 dry-run ----
def stop(step, reason, reply=None):
    trace(step, "stop", reason=reason)
    print(f"step {step} stop: {reason}")
    if reply:
        print("reply:", reply)
    return reply


def run(task, dry_run=False):
    messages = [{"role": "user", "content": task}]
    trace(0, "run_start", task=task, dry_run=dry_run, max_steps=MAX_STEPS)

    for step in range(1, MAX_STEPS + 1):
        message = call_model(step, messages)
        if message is None:
            return stop(step, "model_error")

        calls = message.get("tool_calls") or []
        if not calls:
            return stop(step, "no_tool_calls", message.get("content"))

        messages.append(message)
        for call in calls:
            name, arguments = call["function"]["name"], call["function"]["arguments"]
            args, error = check(name, arguments)

            if dry_run:
                plan = "would_reject" if error else "would_execute"
                trace(step, "dry_run", tool=name, input=arguments, plan=plan, output=error)
                print(f"step {step} dry-run  {plan}  {name} {arguments}")
                continue

            result = error or execute(name, args)
            trace(step, "tool_result", tool_call_id=call["id"], tool=name, input=arguments, output=result)
            detail = "" if result["ok"] else f"  {result['error']['type']}: {result['error']['message']}"
            print(f"step {step} tool_call  {name} {arguments}  ok {result['ok']}{detail}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

        if dry_run:  # 沒有真的結果可以回填，再問模型也沒有意義
            return stop(step, "dry_run")

    return stop(MAX_STEPS, "max_steps")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="可追蹤、可限制的 agent")
    parser.add_argument("task", help="要交給模型的任務")
    parser.add_argument("--dry-run", action="store_true", help="只顯示預計動作，不執行工具")
    options = parser.parse_args()
    if not API_KEY:
        raise SystemExit("請先設定環境變數 NVIDIA_API_KEY")
    run(options.task, options.dry_run)
