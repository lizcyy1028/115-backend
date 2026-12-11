"""改用本機 Ollama 模型執行 Week 2、Week 3，並留下 log。

NVIDIA 帳戶尚待驗證，經老師同意改用本機模型。Ollama 提供與 NVIDIA 相同格式的
OpenAI 相容 Chat Completions API（/v1/chat/completions），所以課程程式不用修改，
這支程式只在執行期間替換各模組的 API_URL 與 MODEL。

用法：
  python run_with_ollama.py week2   # 產生 week2_tool_use_log.md
  python run_with_ollama.py week3   # 產生 week3_log.md

模型預設 qwen2.5:7b，可用環境變數 OLLAMA_MODEL 指定。
"""

import contextlib
import io
import os
import re
import sys
from datetime import datetime
from pathlib import Path

OLLAMA_URL = "http://localhost:11434/v1/chat/completions"
MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
HERE = Path(__file__).resolve().parent

# 課程程式會把這個環境變數放進 Authorization；Ollama 不驗證它。
# 蓋掉它，真的 NVIDIA key 就不會被送到別的地方。
os.environ["NVIDIA_API_KEY"] = "ollama-local"


def use_ollama(module):
    module.API_URL = OLLAMA_URL
    module.MODEL = MODEL


def week2():
    import week2_tool_dispatch as w2

    use_ollama(w2)
    record = {"started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tools": []}
    try:
        w2.run(record)
    except Exception as exc:
        record["error"] = str(exc)
        print("error:", record["error"], file=sys.stderr)
    if "first" in record:
        w2.write_log(record)
        path = w2.FAILED_LOG_PATH if record.get("error") else w2.LOG_PATH
        text = path.read_text(encoding="utf-8")
        note = (
            f"- model：`{MODEL}`，在本機以 Ollama 執行（`{OLLAMA_URL}`）。講義指定 NVIDIA 的 "
            "`minimaxai/minimax-m3.1-flash`；NVIDIA 帳戶尚待驗證，經老師同意改用本機模型。"
            "`week2_tool_dispatch.py` 未修改，只替換 `API_URL` 與 `MODEL`。"
        )
        path.write_text(text.replace(f"- model：`{MODEL}`", note, 1), encoding="utf-8")
    return 1 if record.get("error") else 0


def week3():
    import week3_agent_loop as w3

    use_ollama(w3)
    task = "用 http_get 依序抓取 https://example.com 和 https://example.org，各用一句話說明內容。"
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            w3.run(task)
        except SystemExit:
            print("（API 回應非 2xx，程式停止）")
    text = output.getvalue()
    print(text, end="")

    tool_lines = [line for line in text.splitlines() if " tool_call " in line]
    final_lines = [line for line in text.splitlines() if " final " in line]
    changes = re.findall(r"messages (\d+) -> (\d+)", text)
    lines = [
        "# Week 3 多步執行 log",
        "",
        f"- 執行時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 產生方式：`python run_with_ollama.py week3`",
        f"- 模型：`{MODEL}`，在本機以 Ollama 執行（`{OLLAMA_URL}`）。講義指定 NVIDIA 的 "
        "`minimaxai/minimax-m3.1-flash`；NVIDIA 帳戶尚待驗證，經老師同意改用本機模型。"
        "`week3_agent_loop.py` 未修改，只替換 `API_URL` 與 `MODEL`。",
        f"- 任務：{task}",
        "",
        "## 終端機輸出",
        "",
        "```text",
        text.rstrip(),
        "```",
        "",
        "## messages 數量變化",
        "",
        "| 步驟 | 類型 | messages |",
        "|---|---|---|",
    ]
    for line in text.splitlines():
        match = re.match(r"step (\d+) (tool_call|final)\s+(.*)", line)
        if not match:
            continue
        step, kind, rest = match.groups()
        counts = re.search(r"messages (\d+ -> \d+|\d+)", rest)
        lines.append(f"| {step} | `{kind}` | {counts.group(1) if counts else ''} |")
    lines += [
        "",
        f"共 {len(tool_lines)} 行 `tool_call`、{len(final_lines)} 行 `final`。"
        "每一輪 tool_call 都把 assistant 訊息與 tool 結果 append 到 messages，"
        f"數量變化：{'、'.join(f'{a} → {b}' for a, b in changes) or '無'}。",
        "",
    ]
    (HERE / "week3_log.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n紀錄已寫入：{HERE / 'week3_log.md'}")
    return 0 if final_lines and len(tool_lines) >= 2 else 1


if __name__ == "__main__":
    targets = {"week2": week2, "week3": week3}
    if len(sys.argv) != 2 or sys.argv[1] not in targets:
        sys.exit("用法：python run_with_ollama.py week2 或 week3")
    sys.exit(targets[sys.argv[1]]())
