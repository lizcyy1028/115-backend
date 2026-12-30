"""自己的設計的控制實驗：只改 MAX_SAME_CALLS，其他條件完全相同。

模型的回應有隨機性，所以改用照規則回應的替身模型，不需要金鑰，也不連網路。

  實驗一  模型反覆要求同一份長筆記 → 上限能省下多少？
  實驗二  第一次抓網頁逾時          → 上限會不會擋掉合理的重試？

執行：python3 compare_repeat.py          紀錄寫進 traces/，不覆寫 repo 裡的範例
      python3 compare_repeat.py records  重新產生 repo 裡的範例
"""

import contextlib
import io
import json
import sys
from pathlib import Path
from unittest import mock

import requests

import harness

LIMITS = [0, 1, 2]  # 0 表示不限制
READS = 4
SETTINGS = {  # 固定所有設定，結果才不會受環境變數影響
    "WORKSPACE": (Path(__file__).parent / "workspace").resolve(),
    "ALLOWED_URLS": ["https://example.com/"],
    "MAX_STEPS": 6,
    "MODEL": "stand-in",
    "API_URL": "http://stand-in.invalid/",
    "TOOL_TIMEOUT": 10.0,
}


def ask(name, args):
    call = {"id": "call", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
    return 200, "tool_calls", {"role": "assistant", "content": None, "tool_calls": [call]}


ANSWER = (200, "stop", {"role": "assistant", "content": "完成"})


def tool_results(messages):
    return [json.loads(message["content"]) for message in messages if message["role"] == "tool"]


def rereading_model(messages):
    """不管結果如何，都要求同一份筆記 READS 次才回答。"""
    if len(tool_results(messages)) < READS:
        return ask("read_file", {"path": "long_notes.txt"})
    return ANSWER


def retrying_model(messages):
    """抓不到網頁就再試一次；成功或被告知重複時才回答。"""
    results = tool_results(messages)
    if results and (results[-1]["ok"] or results[-1]["error"]["type"] == "repeated_call"):
        return ANSWER
    return ask("http_get", {"url": "https://example.com/"})


def run(model, limit, path, expected, replies=()):
    """執行一次，回傳 (每一筆工具結果的紀錄, 每一輪 messages 的 JSON 字元數)。"""
    sizes = []

    def measured_model(messages):
        sizes.append(len(json.dumps(messages, ensure_ascii=False)))
        return model(messages)

    trace = harness.Trace(path)
    with mock.patch.multiple(harness, MAX_SAME_CALLS=limit, **SETTINGS):
        with mock.patch.object(harness, "call_model", measured_model):
            with mock.patch.object(requests, "get", side_effect=list(replies)):
                with contextlib.redirect_stdout(io.StringIO()):
                    reason = harness.run("比較重複呼叫限制", trace)
    rows = [json.loads(line) for line in trace.path.read_text(encoding="utf-8").splitlines()]
    results = [row for row in rows if row["event"] == "tool_result"]
    outcomes = [row.get("error", "成功") for row in results]
    bad_status = [row for row in results if row.get("status_code") not in (None, 200)]
    if reason != "no_tool_calls" or outcomes != expected or bad_status:  # 例如缺少測試資料
        raise RuntimeError(f"實驗沒有照預期執行：{reason} {outcomes}")
    return results, sizes


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "traces")
    print(f"實驗一：連續要求 long_notes.txt {READS} 次（單位：字元，messages 以 JSON 計算）\n")
    print("| 上限 | 實際讀檔次數 | 工具結果合計 | 最後一輪 messages | 每一輪 messages 合計 |")
    print("|---|---:|---:|---:|---:|")
    for limit in LIMITS:
        allowed = limit or READS
        expected = ["成功"] * allowed + ["repeated_call"] * (READS - allowed)
        results, sizes = run(rereading_model, limit, folder / f"reread_limit{limit}.jsonl", expected)
        reads = sum(row["ok"] for row in results)
        returned = sum(row["returned_chars"] for row in results)
        print(f"| {limit or '不限制'} | {reads} | {returned} | {sizes[-1]} | {sum(sizes)} |")

    print("\n實驗二：第一次抓網頁逾時，第二次正常\n")
    print("| 上限 | 工具結果 | 有沒有拿到網頁 |")
    print("|---|---|---|")
    for limit in LIMITS:
        page = mock.Mock(status_code=200, text="hello", headers={})
        expected = ["timeout", "repeated_call" if limit == 1 else "成功"]
        replies = [requests.Timeout(), page]
        results, _ = run(
            retrying_model, limit, folder / f"retry_limit{limit}.jsonl", expected, replies
        )
        outcomes = " → ".join(row.get("error", "成功") for row in results)
        print(f"| {limit or '不限制'} | {outcomes} | {'有' if results[-1]['ok'] else '沒有'} |")


if __name__ == "__main__":
    main()
