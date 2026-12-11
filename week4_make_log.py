"""產生 Week 4 的成功／失敗 log：week4_log.md。

依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」Week 4。
https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）

用法：
  python week4_make_log.py          # 講義第 5、7 節：本機工具層 + 替身模型，不需要 API key
  python week4_make_log.py --real   # 另外用 NVIDIA 模型跑失敗、成功各一組（需要 NVIDIA_API_KEY）

不會修改 week4_multi_tools.py；替身模型只在這支程式執行期間替換 call_model。
"""

import contextlib
import functools
import http.server
import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import week4_multi_tools as agent

LOG_PATH = Path(__file__).resolve().parent / "week4_log.md"
TASK = "先讀 notes.txt；讀不到就抓 https://example.com，並說明兩次結果的差別。"

# 講義第 5 節的七個案例
CASES = [
    ("rm_rf", '{"path": "/"}'),
    ("http_get", '{"url": '),
    ("http_get", "{}"),
    ("read_file", '{"path": "notes.txt"}'),
    ("http_get", '{"url": "http://127.0.0.1:8000/"}'),
    ("http_get", '{"url": "http://127.0.0.1:8000/missing"}'),
    ("http_get", '{"url": "http://127.0.0.1:8001/"}'),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_local_targets(site_dir):
    """port 8000：真的 HTTP 伺服器；port 8001：接受連線但永遠不回應。"""
    (Path(site_dir) / "index.html").write_text("<p>hello</p>\n", encoding="utf-8")
    handler = functools.partial(QuietHandler, directory=site_dir)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    silent = socket.socket()
    silent.bind(("127.0.0.1", 8001))
    silent.listen()
    return server, silent


def run_cases():
    rows = []
    for name, arguments in CASES:
        started = time.monotonic()
        result = agent.dispatch(name, arguments)
        rows.append((name, arguments, result, time.monotonic() - started))
    return rows


def stand_in_run():
    """講義第 7 節：照劇本回傳 tool_calls 的替身模型。"""
    script = [
        ("read_file", '{"path": "notes.txt"}'),
        ("http_get", '{"url": "http://127.0.0.1:8000/"}'),
    ]

    def stand_in_model(messages):
        index = len([m for m in messages if m["role"] == "tool"])
        if index < len(script):
            name, arguments = script[index]
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": f"call_{index + 1}",
                        "type": "function",
                        "function": {"name": name, "arguments": arguments},
                    }
                ],
            }
        results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        print("model sees:", [(item["tool"], item["ok"]) for item in results])
        return {"role": "assistant", "content": "讀不到 notes.txt，改用 http_get 拿到 200。"}

    real_call_model = agent.call_model
    agent.call_model = stand_in_model
    try:
        return capture_run("先讀 notes.txt；讀不到就抓本機的首頁。")
    finally:
        agent.call_model = real_call_model


def capture_run(task):
    """執行 agent.run，記下終端機輸出與每一筆回填給模型的 tool 結果。"""
    tool_results = []
    real_dispatch = agent.dispatch

    def recording_dispatch(name, arguments):
        result = real_dispatch(name, arguments)
        tool_results.append(result)
        return result

    agent.dispatch = recording_dispatch
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            try:
                agent.run(task)
            except SystemExit:
                print("（API 回應非 2xx，程式停止）")
    finally:
        agent.dispatch = real_dispatch
    return redact(output.getvalue()), tool_results


def redact(text):
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    return text.replace(key, "***") if key else text


def real_runs():
    """失敗組：notes.txt 不存在；成功組：notes.txt 存在。"""
    notes = Path("notes.txt")
    if notes.exists():
        raise SystemExit("目前資料夾已有 notes.txt；請先移走，才能跑出失敗組。")
    failure = capture_run(TASK)
    notes.write_text("Week 4 測試筆記：這個檔案存在，read_file 應該成功。\n", encoding="utf-8")
    try:
        success = capture_run(TASK)
    finally:
        notes.unlink()
    return failure, success


def code_block(text, lang="text"):
    return [f"```{lang}", text.rstrip(), "```", ""]


def run_section(title, note, run):
    output, tool_results = run
    lines = [f"### {title}", "", note, ""]
    lines += code_block(output)
    lines += ["回填給模型的 tool 結果（`role: \"tool\"` 的 content）：", ""]
    lines += code_block("\n".join(json.dumps(r, ensure_ascii=False) for r in tool_results), "json")
    return lines


def write_log(rows, stand_in, real):
    lines = [
        "# Week 4 成功／失敗 log",
        "",
        f"- 產生時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "- 產生方式：`python week4_make_log.py`" + (" --real" if real else ""),
        "- 本機測試目標：`127.0.0.1:8000` 為 HTTP 伺服器，`127.0.0.1:8001` 接受連線但不回應。",
        "",
        "## 1. 工具層：七種情況（講義第 5 節）",
        "",
        "直接以固定字串呼叫 `dispatch`，不經過模型。",
        "",
        "| 工具 | arguments | 結果 | error.type / status | 耗時 |",
        "|---|---|---|---|---|",
    ]
    for name, arguments, result, elapsed in rows:
        if result["ok"]:
            outcome, detail = "成功 `ok: true`", f"status {result['result']['status_code']}"
        else:
            outcome, detail = "失敗 `ok: false`", f"`{result['error']['type']}`"
        args_cell = arguments.replace("|", "\\|")
        lines.append(f"| `{name}` | `{args_cell}` | {outcome} | {detail} | {elapsed:.1f}s |")
    lines += ["", "每一筆回填內容：", ""]
    lines += code_block(
        "\n".join(json.dumps(result, ensure_ascii=False) for _, _, result, _ in rows), "json"
    )
    lines += ["## 2. 迴圈中的失敗回填（講義第 7 節，替身模型）", ""]
    lines += run_section(
        "失敗後換工具成功",
        "`call_model` 換成照劇本回應的替身模型：第 1 輪要求 `read_file`（失敗），第 2 輪要求 `http_get`（成功）。"
        "最後的 reply 是劇本中的固定文字，不是 NVIDIA 模型產生的。這一節驗證的是：失敗結果有寫進 `messages`，迴圈沒有中斷。",
        stand_in,
    )
    lines += ["## 3. NVIDIA 模型實際執行（講義第 8 節）", ""]
    if real:
        failure, success = real
        lines += run_section("失敗組：notes.txt 不存在", f"任務：{TASK}", failure)
        lines += run_section("成功組：notes.txt 存在", f"任務：{TASK}", success)
    else:
        lines += ["尚未執行：需要 NVIDIA API Key。取得後執行 `python week4_make_log.py --real` 補上失敗、成功兩組。", ""]
    LOG_PATH.write_text("\n".join(lines), encoding="utf-8")


def main():
    real_mode = "--real" in sys.argv[1:]
    if real_mode and not os.environ.get("NVIDIA_API_KEY", "").strip():
        raise SystemExit("--real 需要先設定 NVIDIA_API_KEY。")
    if Path("notes.txt").exists():
        raise SystemExit("目前資料夾已有 notes.txt；七種情況需要它不存在，請先移走。")

    with tempfile.TemporaryDirectory() as site_dir:
        server, silent = start_local_targets(site_dir)
        try:
            print("執行七種情況（timeout 那一筆需要 10 秒）…")
            rows = run_cases()
            print("執行替身模型…")
            stand_in = stand_in_run()
        finally:
            server.shutdown()
            server.server_close()
            silent.close()

    real = None
    if real_mode:
        print("執行 NVIDIA 模型：失敗組、成功組…")
        real = real_runs()

    write_log(rows, stand_in, real)
    print(f"已寫入：{LOG_PATH}")


if __name__ == "__main__":
    main()
