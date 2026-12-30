"""Week 6：整合驗收——一個可追蹤的 CLI agent。

整合 Week 1 到 Week 5：呼叫模型、執行工具、回填結果、限制行為、留下 trace。
依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」。
https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）

用法：
  python harness.py "任務描述"             執行任務
  python harness.py --dry-run "任務描述"   只顯示預計動作，不執行工具
  python harness.py --show 檔案.jsonl      把 trace 整理成容易閱讀的步驟

每次執行都會覆寫紀錄檔，預設是 demo.jsonl，可用 --trace 換位置。
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import requests

# ---- 1. 設定：全部從環境變數讀，沒設定就用預設值 ----
API_KEY = os.environ.get("NVIDIA_API_KEY", "").strip()
API_URL = os.environ.get("AGENT_API_URL", "https://integrate.api.nvidia.com/v1/chat/completions")
MODEL = os.environ.get("AGENT_MODEL", "minimaxai/minimax-m3.1-flash")
TEMPERATURE = float(os.environ.get("AGENT_TEMPERATURE", "1"))
MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "6"))
MAX_SAME_CALLS = int(os.environ.get("AGENT_MAX_SAME_CALLS", "2"))  # 0 表示不限制
MODEL_TIMEOUT = float(os.environ.get("AGENT_MODEL_TIMEOUT", "60"))
TOOL_TIMEOUT = float(os.environ.get("AGENT_TOOL_TIMEOUT", "10"))
WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE", Path(__file__).parent / "workspace")).resolve()
ALLOWED_URLS = os.environ.get("AGENT_ALLOWED_URLS", "https://example.com/").split()  # 用空白分隔
if MAX_STEPS < 1 or MAX_SAME_CALLS < 0 or MODEL_TIMEOUT <= 0 or TOOL_TIMEOUT <= 0:
    raise ValueError("步數上限與逾時必須大於 0，重複次數上限不可小於 0")

SYSTEM_PROMPT = (
    "你是一個會使用工具的助理。需要檔案或網頁的內容時，一定要呼叫工具，不可以自己猜。"
    "有多個項目要處理時，在同一輪一次要求所有需要的工具。"
    "但任務寫明「失敗才做」的步驟，要先看到失敗的結果，下一輪才能要求。"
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


def say(text):
    """終端機的輸出也要遮蔽金鑰。"""
    print(redact(text))


def safe_url(url):
    """去掉網址裡的帳號密碼，以及 ? 與 # 之後的部分。"""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return "(invalid URL)"
        return parts._replace(netloc=parts.netloc.rpartition("@")[2], query="", fragment="").geturl()
    except ValueError:
        return "(invalid URL)"


def safe_input(name, arguments):
    """參數剛好是這個工具要的那一個文字欄位才寫進紀錄；其他情況只記長度。"""
    try:
        field = TOOLS[name]["schema"]["function"]["parameters"]["required"][0]
        args = json.loads(arguments)
        if list(args) == [field] and isinstance(args[field], str):
            value = args[field]
            return {field: (safe_url(value) if field == "url" or "://" in value else value)[:200]}
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    return {"unreadable_chars": len(str(arguments))}


def outline(event, data):
    """任務、訊息、檔案與網頁的內容都不寫進紀錄，只留長度與判斷需要的欄位。"""
    data = dict(data)
    if event == "run_start":
        data["task_chars"] = len(data.pop("task"))
    elif event == "model_request":
        data["url"] = safe_url(data["url"])
        data["new_roles"] = [message["role"] for message in data.pop("new_messages")]
    elif event == "model_response":
        data["content_chars"] = len(data.pop("content") or "")
        data["tool_calls"] = [
            {
                "id": call["id"],
                "name": call["function"]["name"],
                "input": safe_input(call["function"]["name"], call["function"]["arguments"]),
            }
            for call in data["tool_calls"]
        ]
    elif event in ("tool_result", "dry_run"):
        data["input"] = safe_input(data["tool"], data["input"])
        output = data.pop("output")
        if output is not None:
            data["ok"] = output["ok"]
            data["returned_chars"] = len(json.dumps(output, ensure_ascii=False))
            if output["ok"]:
                data["status_code"] = output["result"].get("status_code")
            else:
                data["error"] = output["error"]["type"]
                data["message"] = output["error"]["message"]
    return data


class Trace:
    def __init__(self, path="demo.jsonl"):
        self.run_id = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")  # 每次執行都重新寫入

    def write(self, step, event, **data):
        record = {
            "time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            "step": step,
            "event": event,
            **redact(outline(event, data)),
        }
        # backslashreplace：遇到無法存成 UTF-8 的字元時改寫成 \udXXX，不讓程式中斷
        with self.path.open("a", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---- 3. 工具與護欄 ----
class PageText(HTMLParser):
    """只收集網頁的文字，略過標籤、script 與 style。"""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skipping = False

    def handle_starttag(self, tag, attrs):
        self.skipping = tag in ("script", "style")
        self.parts.append(" ")

    def handle_endtag(self, tag):
        self.skipping = False
        self.parts.append(" ")

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def read_page(resp):
    """HTML 先轉成文字再截取，否則前 300 字幾乎都是 CSS，模型會自己編出後面的內容。"""
    text, cut = resp.text, False
    if "html" in resp.headers.get("Content-Type", "").lower():
        page = PageText()
        page.feed(text[:20_000])  # 舊版 Python 解析惡意的長網頁會很慢，所以限制長度
        page.close()
        cut = len(text) > 20_000
        text = " ".join("".join(page.parts).split())
    return {"status_code": resp.status_code, "body_summary": text[:300], "truncated": cut or len(text) > 300}


def http_get(url):
    resp = requests.get(url, timeout=TOOL_TIMEOUT, allow_redirects=False)
    return {"url": url, **read_page(resp)}


def resolve_path(path):
    """把 ../ 和符號連結展開成真正的位置；檢查、計數與讀檔都用這個結果，才不會對不上。"""
    return (WORKSPACE / path).resolve()


def read_file(path):
    text = resolve_path(path).read_text(encoding="utf-8")
    return {"path": path, "text": text[:2000], "truncated": len(text) > 2000}


def guard_url(args):
    """可以執行就回傳 None；要拒絕就回傳原因。"""
    if args["url"] not in ALLOWED_URLS:
        return "URL not allowed; use only the URLs listed in the tool description"
    return None


def guard_path(args):
    try:
        target = resolve_path(args["path"])
    except (ValueError, OSError, RuntimeError) as exc:  # 例如路徑含有空字元
        return f"invalid path: {type(exc).__name__}"
    if not target.is_relative_to(WORKSPACE):
        return "path is outside the workspace"
    if target.suffix != ".txt":
        return "only .txt files are allowed"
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
            f"Fetch only {' '.join(ALLOWED_URLS)} over HTTP GET. Return the status code and the start of the page text.",
            "url",
            "Absolute http(s) URL to fetch.",
        ),
        "handler": http_get,
        "guard": guard_url,
    },
    "read_file": {
        "schema": make_schema(
            "read_file",
            "Read a UTF-8 .txt file from the workspace.",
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
    unknown = [key for key in args if key not in required]
    if unknown:
        return None, fail(name, "unknown_argument", f"only allowed: {', '.join(required)}")
    not_text = [key for key in required if not isinstance(args[key], str)]
    if not_text:
        return None, fail(name, "bad_argument_type", f"must be a string: {', '.join(not_text)}")

    reason = tool["guard"](args)
    if reason:
        return None, fail(name, "permission_denied", reason)
    return args, None


def same_call_key(name, args):
    """同一個工具加同樣的參數，就是同一個呼叫；a.txt 與 ./a.txt 也算同一份檔案。"""
    if name == "read_file":
        args = {**args, "path": str(resolve_path(args["path"]))}
    return name, json.dumps(args, sort_keys=True)


def check_repeat(name, args, counts):
    """自己的設計：同一個呼叫超過 MAX_SAME_CALLS 次就不執行，請模型改用已經拿到的結果。"""
    key = same_call_key(name, args)
    counts[key] = counts.get(key, 0) + 1
    if MAX_SAME_CALLS and counts[key] > MAX_SAME_CALLS:
        return fail(
            name,
            "repeated_call",
            f"already called {MAX_SAME_CALLS} times with the same arguments; use the earlier results",
        )
    return None


def execute(name, args):
    try:
        return ok(name, TOOLS[name]["handler"](**args))
    except FileNotFoundError:
        return fail(name, "file_not_found", f"no file at {str(args.get('path'))[:200]}")
    except requests.Timeout:
        return fail(name, "timeout", f"no answer within {TOOL_TIMEOUT} seconds")
    except requests.RequestException as exc:
        return fail(name, "connection_error", type(exc).__name__)
    except Exception as exc:
        return fail(name, "tool_crashed", type(exc).__name__)


# ---- 4. 呼叫模型 ----
class ModelError(Exception):
    """模型這一端失敗：逾時、連不上、狀態碼不是 2xx，或回應格式不對。"""

    def __init__(self, message, status=None, reason="model_error", detail=""):
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.detail = detail  # 對方回傳的原文，只顯示在終端機，不寫進紀錄


def has_text(value):
    return isinstance(value, str) and value.strip() != ""


def read_reply(body):
    """取出 assistant 訊息並檢查格式；有任何不對就拋出例外，不執行任何工具。"""
    choice = body["choices"][0]
    message = choice["message"]
    content, calls = message.get("content"), message.get("tool_calls")
    if message["role"] != "assistant":
        raise ValueError
    if not (content is None or isinstance(content, str)) or not (calls is None or isinstance(calls, list)):
        raise ValueError
    for call in calls or []:
        function = call["function"]
        if call["type"] != "function" or not isinstance(function["arguments"], str):
            raise ValueError
        if not has_text(call["id"]) or not has_text(function["name"]):
            raise ValueError
    if len({call["id"] for call in calls or []}) != len(calls or []):  # 同一輪的 id 不能重複
        raise ValueError
    if not isinstance(choice.get("finish_reason") or "", str):
        raise ValueError
    if not calls and not has_text(content):  # 沒有文字也沒有工具呼叫，不能當成完成
        raise ValueError
    return choice.get("finish_reason"), dict(message)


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
            allow_redirects=False,
        )
    except requests.Timeout:
        raise ModelError(f"no answer within {MODEL_TIMEOUT} seconds", reason="timeout")
    except requests.RequestException as exc:
        raise ModelError(type(exc).__name__, detail=str(exc)[:200])
    if not 200 <= resp.status_code < 300:
        raise ModelError(f"HTTP {resp.status_code}", resp.status_code, detail=resp.text[:200])
    try:
        finish_reason, message = read_reply(resp.json())
        return resp.status_code, finish_reason, message
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        raise ModelError("unexpected response body", resp.status_code)


# ---- 5. 執行迴圈 ----
def run(task, trace, dry_run=False):
    """執行任務，回傳停止原因。每一次執行的 trace 都以 stop 結尾。"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]
    trace.write(
        0,
        "run_start",
        task=task,
        dry_run=dry_run,
        model=MODEL,
        max_steps=MAX_STEPS,
        max_same_calls=MAX_SAME_CALLS,
    )
    counts = {}  # 每一種呼叫已經要求過幾次
    sent = 0  # 已經記進 trace 的訊息數；每一輪只記新增的部分
    step = 0

    def stop(reason, **data):
        trace.write(step, "stop", reason=reason, **data)
        say(f"step {step}  停止：{reason}")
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
                say(f"step {step}  模型錯誤：{exc}  {exc.detail}")
                return stop(exc.reason, status=exc.status, message=str(exc))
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
                say(f"\n{message['content']}\n")
                return stop("no_tool_calls")

            messages.append(message)
            for call in calls:
                name, arguments = call["function"]["name"], call["function"]["arguments"]
                args, error = check(name, arguments)
                error = error or check_repeat(name, args, counts)

                if dry_run:
                    plan = "would_reject" if error else "would_execute"
                    trace.write(step, "dry_run", tool=name, input=arguments, plan=plan, output=error)
                    say(f"step {step}  {plan}  {name} {arguments}")
                    continue

                result = error or execute(name, args)
                trace.write(
                    step, "tool_result", tool_call_id=call["id"], tool=name, input=arguments, output=result
                )
                say(f"step {step}  {name} {arguments}  → {summarize(result)}")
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
    except Exception as exc:  # 程式本身的錯誤：先留下停止原因，再照常顯示 traceback
        stop("crashed", message=type(exc).__name__)
        raise


def summarize(result):
    if not result["ok"]:
        return f"失敗 {result['error']['type']}：{result['error']['message']}"
    status = result["result"].get("status_code")
    return f"成功 status {status}" if status else "成功"


# ---- 6. 讀 trace：把 JSONL 整理成一步一步的說明 ----
def show_input(row):
    return json.dumps(row["input"], ensure_ascii=False)


def show(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        event = row["event"]
        if event == "run_start":
            print(f"模型：{row['model']}  步數上限：{row['max_steps']}  重複上限：{row['max_same_calls']}")
        elif event == "model_request":
            roles = ", ".join(row["new_roles"])
            print(f"\n[第 {row['step']} 步]")
            print(f"  Request   {row['method']} {row['url']}")
            print(f"            共 {row['message_count']} 筆訊息，這一步新增：{roles}")
        elif event == "model_response":
            names = ", ".join(call["name"] for call in row["tool_calls"]) or "無"
            print(f"  Response  status {row['status']}  {row['seconds']} 秒  要求的工具：{names}")
        elif event == "tool_result":
            status = f" status {row['status_code']}" if row.get("status_code") else ""
            outcome = f"成功{status}" if row["ok"] else f"失敗 {row['error']}：{row['message']}"
            print(f"  工具      {row['tool']} {show_input(row)}  → {outcome}")
        elif event == "dry_run":
            print(f"  預計      {row['plan']}  {row['tool']} {show_input(row)}")
        elif event == "stop":
            print(f"  停止原因  {row['reason']}  {row.get('message', '')}")
        elif event == "tool":  # Week 5 的固定測試
            print(f"第 {row['step']} 筆  {row['tool']} {row['path']}  → {row['outcome']}")


# ---- 7. CLI ----
def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="可追蹤、可限制的 CLI agent")
    parser.add_argument("task", nargs="?", help="要交給模型的任務")
    parser.add_argument("--dry-run", action="store_true", help="只顯示預計動作，不執行工具")
    parser.add_argument("--trace", metavar="檔案", default="demo.jsonl", help="trace 的位置（預設 demo.jsonl）")
    parser.add_argument("--show", metavar="檔案", help="讀取一份 trace 並顯示每一步")
    options = parser.parse_args()

    if options.show:
        try:
            show(options.show)
        except (OSError, ValueError, KeyError, TypeError):
            parser.error(f"無法讀取 {options.show}：檔案不存在，或不是 harness.py 產生的 trace")
        return 0
    if not options.task:
        parser.error('請提供任務，例如：python harness.py "讀 notes.txt 並說明內容"')
    if not API_KEY:
        parser.error("請先設定環境變數 NVIDIA_API_KEY")

    if not options.trace.endswith(".jsonl"):  # 會覆寫檔案，避免打錯字蓋掉別的東西
        parser.error("--trace 的檔名必須以 .jsonl 結尾")

    trace = Trace(options.trace)
    reason = run(options.task, trace, options.dry_run)
    print(f"trace：{trace.path}")
    return 0 if reason in ("no_tool_calls", "dry_run") else 1


if __name__ == "__main__":
    sys.exit(main())
