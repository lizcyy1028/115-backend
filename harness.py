"""Week 6：整合驗收——一個可追蹤的 CLI agent。

整合 Week 1 到 Week 5：呼叫模型、執行工具、回填結果、限制行為、留下 trace。
依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」。
https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）

用法：
  python harness.py "任務描述"             執行任務
  python harness.py --dry-run "任務描述"   只顯示預計動作，不執行工具
  python harness.py --show 檔案.jsonl      把 trace 整理成容易閱讀的步驟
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
TEMPERATURE = float(os.environ.get("AGENT_TEMPERATURE", "1"))
MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "6"))
MODEL_TIMEOUT = float(os.environ.get("AGENT_MODEL_TIMEOUT", "60"))
TOOL_TIMEOUT = float(os.environ.get("AGENT_TOOL_TIMEOUT", "10"))
WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE", "workspace")).resolve()

SYSTEM_PROMPT = (
    "你是一個會使用工具的助理。需要檔案或網頁的內容時，一定要呼叫工具，不可以自己猜。"
    "有多個項目要處理時，在同一輪一次要求所有需要的工具。"
    "全部項目都有結果之後才回答，不要先說接下來要做什麼。"
    "只根據工具回傳的結果作答；工具失敗時，說明失敗原因。最後用繁體中文回答。"
)


# ---- 2. trace：每發生一件事，就在檔案尾端加一行 JSON ----
def redact(value):
    """把內容裡的 API key 換成 ***；清單和字典就一層一層往裡面找。"""
    if isinstance(value, str) and API_KEY:
        return value.replace(API_KEY, "***")
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


class Trace:
    def __init__(self, path=None):
        self.run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.path = Path(path or f"traces/{self.run_id}.jsonl")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, step, event, **data):
        record = {
            "time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            "step": step,
            "event": event,
            **redact(data),
        }
        # backslashreplace：遇到無法存成 UTF-8 的字元時改寫成 \udXXX，不讓程式中斷
        with self.path.open("a", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---- 3. 工具與護欄 ----
def http_get(url):
    resp = requests.get(url, timeout=TOOL_TIMEOUT)
    return {"url": url, "status_code": resp.status_code, "body_summary": resp.text[:300]}


def read_file(path):
    text = (WORKSPACE / path).read_text(encoding="utf-8")
    return {"path": path, "text": text[:2000], "truncated": len(text) > 2000}


def guard_url(args):
    """可以執行就回傳 None；要拒絕就回傳原因。"""
    if not args["url"].startswith(("http://", "https://")):
        return "only http:// and https:// URLs are allowed"
    return None


def guard_path(args):
    try:
        target = (WORKSPACE / args["path"]).resolve()  # 把 ../ 和符號連結展開成真正的位置
    except (ValueError, OSError, RuntimeError) as exc:  # 例如路徑含有空字元
        return f"invalid path: {exc}"
    if not target.is_relative_to(WORKSPACE):
        return f"path is outside the workspace: {args['path']}"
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
            "Fetch one URL over HTTP GET. Return the status code and the start of the body.",
            "url",
            "Absolute http(s) URL to fetch.",
        ),
        "handler": http_get,
        "guard": guard_url,
    },
    "read_file": {
        "schema": make_schema(
            "read_file",
            "Read a UTF-8 text file from the workspace.",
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

    required = tool["schema"]["function"]["parameters"]["required"]
    missing = [key for key in required if key not in args]
    if missing:
        return None, fail(name, "missing_argument", f"missing: {', '.join(missing)}")
    not_text = [key for key in required if not isinstance(args[key], str)]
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


# ---- 4. 呼叫模型 ----
class ModelError(Exception):
    """模型這一端失敗：連不上、狀態碼不是 2xx，或回應格式不對。"""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def call_model(messages):
    """送出一次 Request，回傳 (status, finish_reason, assistant 訊息)。"""
    try:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": MODEL,
                "messages": messages,
                "tools": [tool["schema"] for tool in TOOLS.values()],
                "max_tokens": 512,
                "temperature": TEMPERATURE,
                "top_p": 0.95,
            },
            timeout=MODEL_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise ModelError(f"{type(exc).__name__}: {exc}"[:200])
    if not resp.ok:
        raise ModelError(resp.text[:200], resp.status_code)
    try:
        choice = resp.json()["choices"][0]
        message = dict(choice["message"])
        for call in message.get("tool_calls") or []:  # 缺少任何一個欄位就視為格式不對
            call["id"], call["function"]["name"], call["function"]["arguments"]
        return resp.status_code, choice.get("finish_reason"), message
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        raise ModelError("unexpected response body", resp.status_code)


# ---- 5. 執行迴圈 ----
def run(task, trace, dry_run=False):
    """執行任務，回傳停止原因。每一次執行的 trace 都以 stop 結尾。"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]
    trace.write(0, "run_start", task=task, dry_run=dry_run, model=MODEL, max_steps=MAX_STEPS)
    sent = 0  # 已經記進 trace 的訊息數；每一輪只記新增的部分
    step = 0

    def stop(reason, **data):
        trace.write(step, "stop", reason=reason, **data)
        print(f"step {step}  停止：{reason}")
        return reason

    try:
        for step in range(1, MAX_STEPS + 1):
            trace.write(
                step,
                "model_request",
                method="POST",
                url=API_URL,
                message_count=len(messages),
                new_messages=messages[sent:],
            )
            sent = len(messages)
            started = time.monotonic()
            try:
                status, finish_reason, message = call_model(messages)
            except ModelError as exc:
                print(f"step {step}  模型錯誤：status {exc.status}  {exc}")
                return stop("model_error", status=exc.status, message=str(exc))
            calls = message.get("tool_calls") or []
            trace.write(
                step,
                "model_response",
                status=status,
                seconds=round(time.monotonic() - started, 2),
                finish_reason=finish_reason,
                content=message.get("content"),
                tool_calls=calls,
            )

            if not calls:
                print(f"\n{message.get('content') or '（模型沒有回覆文字）'}\n")
                return stop("no_tool_calls")

            messages.append(message)
            for call in calls:
                name, arguments = call["function"]["name"], call["function"]["arguments"]
                args, error = check(name, arguments)

                if dry_run:
                    plan = "would_reject" if error else "would_execute"
                    trace.write(step, "dry_run", tool=name, input=arguments, plan=plan, output=error)
                    print(f"step {step}  {plan}  {name} {arguments}")
                    continue

                result = error or execute(name, args)
                trace.write(
                    step, "tool_result", tool_call_id=call["id"], tool=name, input=arguments, output=result
                )
                print(f"step {step}  {name} {arguments}  → {summarize(result)}")
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

            if dry_run:  # 沒有真的結果可以回填，再問模型也沒有意義
                return stop("dry_run")
        return stop("max_steps")
    except KeyboardInterrupt:
        return stop("interrupted")


def summarize(result):
    if not result["ok"]:
        return f"失敗 {result['error']['type']}：{result['error']['message']}"
    status = result["result"].get("status_code")
    return f"成功 status {status}" if status else "成功"


# ---- 6. 讀 trace：把 JSONL 整理成一步一步的說明 ----
def show(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        event = row["event"]
        if event == "run_start":
            print(f"任務：{row['task']}\n模型：{row['model']}  步數上限：{row['max_steps']}")
        elif event == "model_request":
            roles = ", ".join(message["role"] for message in row["new_messages"])
            print(f"\n[第 {row['step']} 步]")
            print(f"  Request   {row['method']} {row['url']}")
            print(f"            共 {row['message_count']} 筆訊息，這一步新增：{roles}")
        elif event == "model_response":
            names = ", ".join(call["function"]["name"] for call in row["tool_calls"]) or "無"
            print(f"  Response  status {row['status']}  {row['seconds']} 秒  要求的工具：{names}")
        elif event == "tool_result":
            print(f"  工具      {row['tool']} {row['input']}  → {summarize(row['output'])}")
        elif event == "dry_run":
            print(f"  預計      {row['plan']}  {row['tool']} {row['input']}")
        elif event == "stop":
            detail = f"  status {row['status']}  {row['message']}" if "message" in row else ""
            print(f"  停止原因  {row['reason']}{detail}")


# ---- 7. CLI ----
def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="可追蹤、可限制的 CLI agent")
    parser.add_argument("task", nargs="?", help="要交給模型的任務")
    parser.add_argument("--dry-run", action="store_true", help="只顯示預計動作，不執行工具")
    parser.add_argument("--trace", metavar="檔案", help="trace 的存放位置（預設 traces/時間.jsonl）")
    parser.add_argument("--show", metavar="檔案", help="讀取一份 trace 並顯示每一步")
    options = parser.parse_args()

    if options.show:
        try:
            show(options.show)
        except (OSError, ValueError, KeyError, TypeError):
            parser.error(f"無法讀取 {options.show}：檔案不存在，或不是 harness.py 產生的 trace")
        return 0
    if not options.task:
        parser.error('請提供任務，例如：python harness.py "讀 sites.txt 並檢查每個網址"')
    if not API_KEY:
        parser.error("請先設定環境變數 NVIDIA_API_KEY")

    trace = Trace(options.trace)
    reason = run(options.task, trace, options.dry_run)
    print(f"trace：{trace.path}")
    return 0 if reason in ("no_tool_calls", "dry_run") else 1


if __name__ == "__main__":
    sys.exit(main())
