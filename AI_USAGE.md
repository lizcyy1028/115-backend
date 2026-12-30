# AI 使用紀錄

依課程首頁「AI 協作與責任」與「作業」的規定，揭露本 repo 使用 AI 的方式，並提交規定的四項資料：去識別化的問題與上下文、模型提出的 diff、實際執行的測試輸出，以及接受或修改的理由。

## 摘要

- **工具**：
  - Week 1（2026-11-13 至 11-20）：Codex、Gemini、Claude（見文末「Week 1」）。
  - Week 2 到 Week 4（2026-11-27 至 12-11）：Claude Code（Anthropic 的 AI 程式助理，模型 Claude Opus 5.5），在本機終端機中操作本 repo。
  - Week 5、Week 6、期末作業與延伸的網頁服務（2026-12-24 起）：Claude Code，模型 Claude Opus 5.6。
  - 期末作業審查（2026-12-31）：Codex，只有讀取權限，依作業要求逐項審查並找出問題，沒有直接修改檔案。
- **範圍**：Week 1 到 Week 6 與期末專題的程式、log 與 README 都有 AI 協助。每一項 AI 產出都能對應到 commit、測試與 log（見第 2、3 節與「Week 1」）。
- **程式以講義為準**：Week 3、Week 4 的程式採用講義原文，已逐字比對確認；Week 2 的擴寫附上完整 diff。`harness.py` 由 AI 以前幾週的程式為底撰寫（當時講義的 Week 5、Week 6 只有大綱）；講義 12/27 補上完整內容後，Week 5 改用講義的程式。
- **秘密不交給 AI**：沒有把密碼或 NVIDIA API Key 交給 AI，也沒有放進 repo 或 log。
- **主動揭露**：AI 一開始在 Week 2 的 commit 訊息加了共同作者標記，我當時要求移除，並以強制推送覆蓋。之後了解課程規定，改為用本檔案集中、完整地揭露 AI 的使用方式。

## 我的決定與參與

程式與文件由 AI 撰寫，以下是由我決定或完成的部分（本節由 AI 依對話紀錄整理）。

- **選定自己的設計**：從 AI 列出的三個方向中選擇「限制重複呼叫」，決定上限為 2 次，並要求先執行給我看。
- **決定期末專題的形式**：個人專題，在自己的電腦上展示，並把程式放上 GitHub。
- **提供正式的作業要求**：AI 對照後發現主要成果應該是命令列的 `harness.py`，原本做的網頁服務因此改列為延伸。
- **確認並轉述老師的指示**：可以使用替代模型，以及 Week 4 的成功與失敗紀錄要寫成同一個檔案。
- **要求先檢查再繳交**：Week 5、Week 6 確認沒有 bug 後才推上 GitHub；期末作業另外要求 Codex 參與討論，繳交前再對照一次作業要求。
- **要求依規定揭露 AI 使用**：提出課程規定的四項資料還沒處理，要求優先完成；之後要求列出以我口吻寫的句子，並同意修正沒有依據的部分。
- **理解自己的設計**：在 AI 講解後，答對哪一次呼叫會被拒絕、檔案不存在時連續要求三次的結果，以及從第 6 行紀錄分辨修改前後。

## 對照課程的「AI 協作四件事」

| 課程要求 | 我的做法 |
|---|---|
| **先看，再問** | 提供講義網址、repo 與老師的課堂指示，讓 AI 先讀講義的驗收要求，再動手實作 |
| **資料只給必要的** | 沒有把密碼或 API Key 交給 AI。AI 對 NVIDIA 只送過 3 次不帶金鑰的請求：1 次確認網路可通（401），2 次在講解 Week 1 時示範一次 HTTP 交易 |
| **模型提案，Server 決定** | Week 3、4 依我的要求照講義完成；改用本機模型有取得老師同意；AI 在 log 標明實際使用的模型 |
| **測試才算證據** | 每一週都留下可重現的執行紀錄；模擬測試與真實模型的結果分開標示，不把模擬結果當成實際紀錄 |

## 1. 問題與上下文（去識別化）

提供給 AI 的上下文：課程講義網址（agent-runtime 單元）、我的 GitHub repo、本機的作業資料夾，以及老師在課堂上的指示（由我轉述）。

| 日期 | 我向 AI 提出的問題或要求 |
|---|---|
| 11/27 | 檢查 Week 1 是否完整；閱讀 Week 2，列出驗收要求，並準備實作 |
| 11/27 | NVIDIA 帳戶尚待驗證、無法建立 API Key，詢問 Week 2 是否一定需要 key |
| 11/27 | 依講義要求把 Week 2 繳交到 GitHub，並設為公開 |
| 11/27 | 要求 commit 中不要提到使用的 AI 工具（後已改為本檔案揭露，見摘要） |
| 11/27 | 詢問 Week 2 的程式是怎麼寫出來的、是否照教材，並要求從 Week 1 開始講解 |
| 12/11 | 依講義要求把 Week 3 放進 repo；逐項檢查是否達到驗收要求 |
| 12/11 | 完成 Week 4，並顯示執行畫面，讓我看實作過程 |
| 12/11 | 依老師要求，把 Week 4 的成功、失敗 log 寫成一個檔案 |
| 12/11 | 詢問沒有 NVIDIA key 的替代方案，選擇改用本機 Ollama 模型產生 Week 2 到 Week 4 的 log，並轉述老師同意使用替代方案 |
| 12/11 | 詢問期末專題可以在六週骨架上擴充哪些功能 |
| 12/11 | 依課程規定整理本 AI 使用紀錄 |
| 12/24 | 閱讀 Week 5 講義並整理驗收要求 |
| 12/24 | 撰寫 Week 5 並實際執行給我看；看過結果後，同意補文件並推上 GitHub |
| 12/24 | 要求先確認 Week 5 檢查無誤，再開始做 Week 6 |
| 12/24 | 要求確認 Week 5、Week 6 沒有 bug 之後，一起推上 GitHub |
| 12/24 | 討論期末專題的方向：個人專題、在自己的電腦上展示；AI 依課程要求規劃為 API、資料庫、認證、部署、log |
| 12/24 | 看過第 1 步「API 與資料庫」的執行結果後，要求推上 GitHub，再接著做登入與權限 |
| 12/24 | 看過第 2 步的執行結果後，要求把剩下的步驟全部做完 |
| 12/24 | 選擇以 Homebrew 安裝 Docker 工具，並要求測試後推上 GitHub |
| 12/31 | 提供期末作業的要求，由 AI 對照 repo 找出不符合的地方 |
| 12/31 | 從 AI 列出的三個方向中，選擇「限制重複呼叫」作為自己的設計，並決定上限為 2 次 |
| 12/31 | 要求 Claude Code 與 Codex 討論，完成期末作業 |
| 12/31 | 要求 AI 先補上設計的觀察與缺點並提交，之後再向我講解 |

## 2. 模型提出的 diff

每個 commit 就是一份完整的 diff，可用 `git show <commit>` 查看。

| 檔案 | 來源 | commit |
|---|---|---|
| `week2_tool_dispatch.py` | AI 以講義 Week 2 第 5 節範例為基礎擴寫（diff 見下方） | `0e45b51` |
| `week3_agent_loop.py` | 講義 Week 3 第 6 節程式原文；AI 只在檔頭加 6 行出處說明（CC BY 4.0 要求標示） | `9d6c0ba` |
| `week4_multi_tools.py` | 講義 Week 4 第 6 節程式原文；AI 只在檔頭加 6 行出處說明 | `413115f` |
| `week4_make_log.py` | AI 撰寫：啟動本機測試目標，依講義第 5、7、8 節產生 `week4_log.md` | `f94a1d6`、`f373d5c` |
| `run_with_ollama.py` | AI 撰寫：執行期間把 Week 2、3 的 `API_URL`、`MODEL` 換成本機 Ollama，不修改課程程式 | `f373d5c` |
| `README.md` 的 Week 2 到 Week 4 段落、`.gitignore` 一行 | AI 撰寫 | 同上 |
| `week5_trace_guard.py`、`workspace/notes.txt`、`README.md` 的 Week 5 段落 | AI 撰寫；程式以 `week4_multi_tools.py` 為底，可用 `diff week4_multi_tools.py week5_trace_guard.py` 查看差異 | 加入 `week5_trace_guard.py` 的 commit |
| `trace.jsonl` | 程式實際執行產生，未修改 | 同上 |
| `harness.py`、`test_harness.py`、`workspace/sites.txt`、`README.md` 的 Week 6 段落 | AI 撰寫；`harness.py` 以 `week5_trace_guard.py` 為底，可用 `diff week5_trace_guard.py harness.py` 查看差異 | 加入 `harness.py` 的 commit |
| `week5_trace_guard.py` 的修正 | AI 修正：路徑含空字元、模型回應格式異常、無法編碼的字元、極短的金鑰，都不再讓程式中斷或破壞 trace | 同上 |
| `demo_trace.jsonl` | 程式實際執行產生，未修改；12/31 由 `demo.jsonl` 取代 | 同上 |
| `week5_guard.py` | 講義 Week 5 第 1、2 節程式；AI 加上出處說明，並把練習目錄由 `data` 改為 `workspace`。取代 AI 先前撰寫的 `week5_trace_guard.py` | 加入 `week5_guard.py` 的 commit |
| `harness.py` 的重複呼叫限制、紀錄內容與系統提示 | 方向與上限由我決定，程式由 AI 撰寫 | 同上 |
| `compare_repeat.py`、`workspace/long_notes.txt`、`docs/weekly.md`、重寫的 `README.md` | AI 撰寫 | 同上 |
| `demo.jsonl`、`trace.jsonl`、`records/` | 程式實際執行產生，未修改 | 同上 |
| `final/` | AI 撰寫；`harness.py` 沒有修改，由 `final/worker.py` 呼叫 | `git log -- final` |
| `week2_tool_use_log.md`、`week3_log.md`、`week4_log.md` | 程式實際執行產生；`week3_log.md` 的重跑說明由 AI 補充 | `f373d5c` |

<details>
<summary><code>week2_tool_dispatch.py</code> 相對於講義範例的 diff</summary>

主要差異：沒有金鑰時不送出請求；印出 `finish_reason`；以 `RuntimeError` 處理非 2xx 與非 JSON 回應；自動把四個步驟寫入 `week2_tool_use_log.md`。

````diff
--- 講義 Week 2 第 5 節範例
+++ week2_tool_dispatch.py
@@ -1,10 +1,33 @@
+"""Week 2：工具描述與分派——模型提出，程式執行。
+
+依據 Fuyuan Cheng (@gloomcheng) 的「從模型 API 到執行迴圈：六週實作」。
+https://gloomcheng.github.io/115-backend/agent-runtime/ （CC BY 4.0）
+
+一次工具呼叫 = 兩筆 API 交易：
+  1. 第一次呼叫帶 tools，模型回傳 tool_calls（只是建議，還沒執行）。
+  2. 程式依 name 與 arguments 實際執行 http_get。
+  3. 結果以 role: "tool" 回填，tool_call_id 必須等於第一次回應的 id。
+  4. 第二次呼叫不帶 tools，模型只能根據 tool result 回答。
+
+執行後會把重點紀錄寫入 week2_tool_use_log.md（不含 Authorization Header）。
+"""
+
 import json
 import os
+import sys
+from datetime import datetime
+from pathlib import Path
 
-import requests
+try:
+    import requests
+except ImportError:
+    sys.exit("請先執行：python -m pip install -r requirements.txt")
 
 API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
-MODEL = "minimaxai/minimax-m3.1-flash"
+MODEL = os.environ.get("NVIDIA_MODEL", "minimaxai/minimax-m3.1-flash")
+LOG_PATH = Path(__file__).resolve().parent / "week2_tool_use_log.md"
+FAILED_LOG_PATH = Path(__file__).resolve().parent / "week2_tool_use_log_failed.md"
+USER_TASK = "用 http_get 抓取 https://example.com，然後用一句話說明你看到什麼。"
 
 HTTP_GET_TOOL = {
     "type": "function",
@@ -25,8 +48,21 @@
 }
 
 
+def redact(text):
+    key = os.environ.get("NVIDIA_API_KEY", "").strip()
+    return text.replace(key, "***") if key else text
+
+
+def to_json(obj):
+    return json.dumps(obj, ensure_ascii=False, indent=2)
+
+
 def call_model(messages, tools=None):
-    api_key = os.environ["NVIDIA_API_KEY"]
+    """送出一次 Chat Completions 請求，回傳 (status_code, message, finish_reason)。"""
+    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
+    if not api_key or api_key == "YOUR_NVIDIA_API_KEY":
+        raise RuntimeError("尚未設定 NVIDIA_API_KEY；請先取得金鑰。")
+
     payload = {
         "model": MODEL,
         "messages": messages,
@@ -47,14 +83,21 @@
         timeout=60,
     )
     print("status:", resp.status_code)
-    data = resp.json()
+    try:
+        data = resp.json()
+    except ValueError:
+        raise RuntimeError(f"HTTP {resp.status_code}，回應不是 JSON：{resp.text[:200]}")
     if not resp.ok:
-        print("error:", data.get("error", data))
-        raise SystemExit(1)
-    return data["choices"][0]["message"]
+        error = json.dumps(data.get("error", data), ensure_ascii=False)
+        raise RuntimeError(f"HTTP {resp.status_code}：{error}")
 
+    choice = data["choices"][0]
+    print("finish_reason:", choice.get("finish_reason"))
+    return resp.status_code, choice["message"], choice.get("finish_reason")
 
+
 def http_get(url):
+    """真正發出 HTTP 請求的是這個函式，不是模型。"""
     resp = requests.get(url, timeout=10)
     return {
         "status_code": resp.status_code,
@@ -65,33 +108,151 @@
 def dispatch(name, arguments):
     if name != "http_get":
         raise ValueError(f"unknown tool: {name}")
-    args = json.loads(arguments)
+    args = json.loads(arguments)  # arguments 是 JSON 字串，要先轉成 dict
     return http_get(args["url"])
 
 
-if __name__ == "__main__":
-    messages = [
-        {
-            "role": "user",
-            "content": "用 http_get 抓取 https://example.com，然後用一句話說明你看到什麼。",
-        }
-    ]
+def run(record):
+    messages = [{"role": "user", "content": USER_TASK}]
 
-    first = call_model(messages, tools=[HTTP_GET_TOOL])
-    print("tool_calls:", json.dumps(first.get("tool_calls"), ensure_ascii=False, indent=2))
+    print("\n== [1] 第一次 API 呼叫（帶 tools）==")
+    status, first, reason = call_model(messages, tools=[HTTP_GET_TOOL])
+    record["first"] = {"status": status, "finish_reason": reason, "message": first}
+    print("tool_calls:", to_json(first.get("tool_calls")))
     if not first.get("tool_calls"):
-        raise SystemExit("沒有拿到 tool_calls；先檢查工具描述與 user message。")
+        raise RuntimeError("沒有拿到 tool_calls；先檢查工具描述與 user message。")
 
     messages.append(first)
+
+    print("\n== [2] 程式執行工具，回填 role: \"tool\" ==")
     for call in first["tool_calls"]:
-        print("模型建議:", call["function"]["arguments"])
-        result = dispatch(call["function"]["name"], call["function"]["arguments"])
+        name = call["function"]["name"]
+        arguments = call["function"]["arguments"]
+        print("模型建議:", name, arguments)
+        result = dispatch(name, arguments)
         print("程式執行:", json.dumps(result, ensure_ascii=False))
         messages.append({
             "role": "tool",
             "tool_call_id": call["id"],
             "content": json.dumps(result, ensure_ascii=False),
         })
+        record["tools"].append({
+            "id": call["id"],
+            "name": name,
+            "arguments": arguments,
+            "result": result,
+        })
 
-    final = call_model(messages)
+    print("\n== [3] 第二次 API 呼叫（不帶 tools）==")
+    record["second_request"] = [dict(m) for m in messages]
+    status, final, reason = call_model(messages)
+    record["second"] = {"status": status, "finish_reason": reason, "message": final}
+
+    print("\n== [4] 第二次 API 回應 ==")
+    if final.get("tool_calls"):
+        print("模型又提出 tool_calls：任務需要更多步驟，Week 3 會改成迴圈。")
+    if not final.get("content") and reason == "length":
+        print("content 是空的且 finish_reason 為 length：max_tokens 可能被思考過程用完。")
     print("reply:", final.get("content"))
+
+
+def cell(value, limit=120):
+    """把值轉成可以放進 Markdown 表格的一格。"""
+    text = " ".join(str(value).split())
+    if len(text) > limit:
+        text = text[:limit] + "…"
+    return "`" + text.replace("`", "'").replace("|", "\\|") + "`"
+
+
+def write_log(record):
+    first = record.get("first")
+    second = record.get("second")
+    tools = record["tools"]
+    missing = "（未取得）"
+
+    if first and first["message"].get("tool_calls"):
+        suggested = "<br>".join(
+            f"name: {cell(c['function']['name'])}，arguments: {cell(c['function']['arguments'])}"
+            for c in first["message"]["tool_calls"]
+        )
+    else:
+        suggested = missing
+    executed = "<br>".join(
+        f"status_code: {cell(t['result']['status_code'])}，body_summary: {cell(t['result']['body_summary'])}"
+        for t in tools
+    ) or missing
+    ids = "<br>".join(
+        f"tool_call_id: {cell(t['id'])}（與第一次回應的 id 相同）" for t in tools
+    )
+    second_req = f"{ids}；請求未帶 tools" if record.get("second_request") else missing
+    reply = cell(second["message"].get("content")) if second else missing
+
+    lines = [
+        "# Week 2 tool-use 對話紀錄",
+        "",
+        f"- 執行時間：{record['started']}",
+        f"- model：`{MODEL}`",
+        f"- 結果：{'完成' if not record.get('error') else '未完成'}",
+    ]
+    if record.get("error"):
+        lines.append(f"- 錯誤：{cell(record['error'], limit=300)}")
+    lines += [
+        "- Authorization Header 不寫入本紀錄。",
+        "",
+        "## 四步驟重點",
+        "",
+        "| 步驟 | 模型建議 | 程式實際執行 |",
+        "|---|---|---|",
+        f"| 第一次 API 回應 | {suggested} | 尚未執行；只收到建議 |",
+        f"| 工具執行 | 無 | {executed} |",
+        f"| 第二次 API 請求 | 無 | {second_req} |",
+        f"| 第二次 API 回應 | 無 | choices[0].message.content: {reply} |",
+        "",
+        "## 1. 第一次 API 回應（choices[0].message）",
+        "",
+    ]
+    if first:
+        lines += [
+            f"HTTP status: {first['status']}，finish_reason: {first['finish_reason']}",
+            "",
+            "```json", to_json(first["message"]), "```",
+        ]
+    else:
+        lines.append(missing)
+    lines += ["", "## 2. 工具執行結果", ""]
+    if tools:
+        for t in tools:
+            lines += ["```json", to_json(t), "```"]
+    else:
+        lines.append(missing)
+    lines += ["", "## 3. 第二次 API 請求的 messages", ""]
+    if record.get("second_request"):
+        lines += ["```json", to_json(record["second_request"]), "```"]
+    else:
+        lines.append(missing)
+    lines += ["", "## 4. 第二次 API 回應（choices[0].message）", ""]
+    if second:
+        lines += [
+            f"HTTP status: {second['status']}，finish_reason: {second['finish_reason']}",
+            "",
+            "```json", to_json(second["message"]), "```",
+        ]
+    else:
+        lines.append(missing)
+
+    # 失敗的執行另存一份，不覆蓋已成功的紀錄。
+    path = FAILED_LOG_PATH if record.get("error") else LOG_PATH
+    path.write_text(redact("\n".join(lines) + "\n"), encoding="utf-8")
+    print(f"\n紀錄已寫入：{path}")
+
+
+if __name__ == "__main__":
+    record = {"started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tools": []}
+    try:
+        run(record)
+    except Exception as exc:
+        record["error"] = redact(str(exc))
+        print("error:", record["error"], file=sys.stderr)
+    if "first" in record:  # 至少收到一次 API 回應才寫紀錄
+        write_log(record)
+    sys.exit(1 if record.get("error") else 0)
````

</details>

## 3. 實際執行的測試與輸出

| 日期 | 測試 | 結果 | 證據 |
|---|---|---|---|
| 11/27 | 不帶金鑰對 NVIDIA endpoint 送 `curl`（共 3 次） | `HTTP 401`，body 為 `Unauthorized access` | 本檔 |
| 11/27 | Week 2 以假回應測試三種情況：成功、第二次呼叫 400、第一次呼叫 401 | 流程正確；第二次請求未帶 `tools`；`tool_call_id` 一致；紀錄中沒有金鑰 | 本機測試，未進 repo |
| 12/11 | Week 3 以假回應測試 `MAX_STEPS=5` 與 `MAX_STEPS=1` | 輸出形狀與講義範例相同 | 本機測試，未進 repo |
| 12/11 | Week 4 講義第 5 節：七種 `dispatch` 情況 | `ok` 與 `error.type` 均與講義相符 | `week4_log.md` 第 1 節 |
| 12/11 | Week 4 講義第 7 節：替身模型 | 失敗結果寫入 `messages`，下一輪成功 | `week4_log.md` 第 2 節 |
| 12/11 | Ollama `qwen2.5:7b` 的 tool calling 測試 | 回傳 `finish_reason: tool_calls` | 本機 |
| 12/11 | Week 2 以 Ollama 實際執行 | 兩次呼叫完成，四步驟齊全 | `week2_tool_use_log.md` |
| 12/11 | Week 3 以 Ollama 實際執行（共 5 次） | 前 4 次只有 1 行 `tool_call`；第 5 次有 2 行 `tool_call`、1 行 `final` | `week3_log.md` |
| 12/11 | Week 4 以 Ollama 實際執行：失敗組、成功組 | 失敗組 `file_not_found`，下一輪回應提到檔案不存在；成功組 `ok True` | `week4_log.md` 第 3 節 |
| 12/24 | Week 5 直接呼叫 `check`／`execute` 共 9 種情況 | `../`、絕對路徑、指向外部的符號連結、`file://` 均為 `permission_denied`；其餘錯誤類型正確 | 本機測試，未進 repo |
| 12/24 | Week 5 以 Ollama 實際執行 4 次 | 正常、越權、dry-run 符合預期；第 4 次原本要測 `MAX_STEPS=1`，但模型把工具呼叫寫成普通文字，沒有測到 | commit `ffe832d` 的 `trace.jsonl` |
| 12/24 | Week 5 以替身模型測 `max_steps`；另測連線失敗、未設定金鑰 | 分別以 `max_steps`、`model_error` 停止；未設定金鑰時顯示提示並結束 | 本機測試，未進 repo |
| 12/24 | 從 GitHub 重新下載 Week 5 再檢查一次 | 發現路徑含空字元時護欄會拋出例外、程式中斷；修正後回傳 `permission_denied`，其餘檢查通過 | 測試已納入 `test_harness.py` |
| 12/24 | Week 6 以替身模型執行 10 個測試 | 全部通過：回填、路徑護欄、錯誤類型、dry-run、步數上限、模型錯誤與中斷、金鑰遮蔽、異常回應、無法編碼的字元 | `python -m unittest test_harness -v` |
| 12/24 | Week 6 以 Ollama 執行端到端示範，第一版系統提示（3 次） | 3 次都沒有檢查完所有網址就回答 | 本機測試，未進 repo |
| 12/24 | Week 6 修改系統提示後再執行 5 次 | 5 次都檢查完三個網址，狀態碼正確 | 第 1 次的紀錄為 `demo_trace.jsonl` |
| 12/24 | Week 6 以 Ollama 測試越權、dry-run、`AGENT_MAX_STEPS=1` | 分別被拒絕並說明原因、只列出預計動作、以 `max_steps` 停止 | 本機測試，未進 repo |
| 12/24 | 以本機假的模型伺服器，對 Week 5、Week 6 各測 24 種回應（401、500、非 JSON、缺欄位、逾時等） | 第一次 48 項中有 21 項失敗，多為程式中斷、沒有寫下 `stop`；修正後 48 項全部通過 | 本機測試，未進 repo；主要案例已納入 `test_harness.py` |
| 12/24 | 期末專題第 1 步：8 個 API 測試，並以 Ollama 實際執行一個任務 | 通過；任務約 23 秒完成，5 個步驟都存進資料庫 | `python -m unittest final.test_api -v` |
| 12/24 | 期末專題第 1 步：以 `curl` 送出異常輸入、SQL injection 字串、同時 10 個任務 | 損壞的 Unicode 字元原本回 500，修正後回 422；其餘正常 | 已納入 `final/test_api.py` |
| 12/24 | 期末專題第 2 步：新增 8 個認證、權限與內部網址的測試 | 通過；期末專題共 16 個測試 | `python -m unittest final.test_api -v` |
| 12/24 | 期末專題第 2 步：以 `curl` 測沒有 token、竄改 token、讀別人的任務、同時註冊同一個帳號 | 依序為 401、401、403、只有 1 個成功（其餘 409） | 本機測試，未進 repo |
| 12/24 | 期末專題第 2 步：以 Ollama 執行正常任務，以及要求抓取 `127.0.0.1` 的任務 | 正常任務完成；內部網址被 `permission_denied` 拒絕 | 本機測試，未進 repo |
| 12/24 | 期末專題第 3 步：網頁與結構化 log，新增 4 個測試 | 通過；期末專題共 20 個測試 | `python -m unittest final.test_api -v` |
| 12/24 | 期末專題第 3 步：AI 在 Chrome 實際操作註冊、登入失敗、送出任務、越權、內部網址、dry-run、XSS 字串、手機寬度、登出 | 發現任務文字太長時左欄會被撐寬、蓋住，修正後正常；其餘符合預期 | 本機測試，未進 repo |
| 12/24 | 期末專題第 4 步：以 Docker 建置並實際執行 | `/health` 為 healthy；登入、任務、log 正常；容器連得到電腦上的 Ollama；換掉容器後資料還在；映像中沒有金鑰與資料庫；抓取 `host.docker.internal` 被拒絕 | 本機測試，未進 repo |
| 12/31 | 從 GitHub 重新下載，執行講義指定的示範任務（3 次） | 3 次都在同一輪就要求 `read_file` 與 `http_get`，不能證明是失敗後才改用；原因是系統提示要求「一次要求所有需要的工具」 | 本機測試，未進 repo |
| 12/31 | 修改系統提示，比較不同寫法 | 有兩種寫法讓示範任務成功，但「檢查三個網址」變成沒做完，因此不採用；最後採用的寫法兩種任務都完成 | 本機測試，未進 repo |
| 12/31 | 以同一個任務比較重複呼叫限制 | 不限制時第 3 次照樣讀檔；上限 2 次時第 3 次為 `repeated_call` | `records/repeat_before.jsonl`、`records/repeat_after.jsonl` |
| 12/31 | 模型請求逾時（把 `AGENT_MODEL_TIMEOUT` 設為 0.05 秒） | 記下 `timeout` 後停止，沒有狀態碼 | `records/timeout.jsonl` |
| 12/31 | Codex 第一輪審查 | 找到的問題與處理方式見下方 | 本檔 |
| 12/31 | Codex 第二輪審查（修正後的版本） | 核心作業達標，另外找到下方標示「第二輪」的問題 | 本檔 |
| 12/31 | Codex 第三輪審查 | 核心作業達標；再修正四個小問題（標示「第三輪」），修正後沒有再請 Codex 複查 | 本檔 |
| 12/31 | 示範任務的回答是否忠於工具結果（Ollama，同一任務） | 舊版 3 次有 2 次編出網頁沒有的內容；只加上截斷標記 5 次有 1 次；先把 HTML 轉成文字，5 次都沒有 | 本機測試，未進 repo |
| 12/31 | 惡意 HTML 的處理時間 | 第一版寫法最久 36 秒；改用 `HTMLParser` 並限制解析長度後，Python 3.15 最久 0.01 秒，Python 3.9.6 最久約 2 秒 | 本機測試，未進 repo |
| 12/31 | 網頁服務的測試與 Docker 版 | 20 個測試通過；容器內以非 root 執行，示範任務完成 | `final/test_api.py`；Docker 為本機測試 |
| 12/31 | 控制實驗：固定呼叫規則，只改重複上限 | 上限 2 讓最後一輪 `messages` 由 5821 字元減為 3835 字元，且保留一次重試；上限 1 會擋掉合理的重試 | `python3 compare_repeat.py` |
| 12/31 | 以真實模型（Ollama）把同一個任務改成上限 1；另以模擬的連續逾時檢查次數 | 上限 1 從第 2 次起拒絕，回答仍正確；連續兩次逾時後，第 3 次為 `repeated_call` | `records/repeat_limit1.jsonl`；連續逾時為本機測試，未進 repo |
| 12/31 | `harness.py` 的測試 | 18 個全部通過 | `python3 -m unittest test_harness -v` |

### Codex 審查找到的問題

Claude Code 逐項查證後修正：

| 問題 | 處理 |
|---|---|
| README 說講義的檢查「已整合」，但 `harness.py` 其實比講義寬鬆 | 改為只讀 `.txt`、只抓允許清單的網址、不跟隨轉址、拒絕多餘的參數 |
| 模型回應格式異常時，程式會中斷而沒有寫下 `stop`；空的回應被當成完成 | 檢查 `read_reply` 用到的每個欄位；程式本身出錯時也會先寫下 `crashed` |
| 紀錄可能透過網址參數或 API 錯誤原文，寫入任務內容 | 紀錄只留工具自己的文字參數，工具與模型 API 的網址都去掉帳號密碼與 `?` 之後的部分，不寫入 API 錯誤原文 |
| 修改前後的比較不是控制實驗，不能證明節省 | 新增 `compare_repeat.py`，並在 README 寫明短檔案不會比較省 |
| 沒有測試「失敗後才換工具」 | 新增測試，替身模型沒看到失敗就不會換工具 |
| README 指令的行尾註解，在 macOS 預設的 zsh 直接貼上會出錯 | 移除所有行尾註解 |
| 測試結果會受環境變數影響 | 測試與控制實驗都固定自己的設定 |
| 第二輪：`not-a-directory/../notes.txt` 通過檢查卻讀不到，還會用掉 `notes.txt` 的次數 | 檢查、計數與讀檔改用同一個解析後的路徑，並新增測試 |
| 第二輪：空白回答、錯誤型別的 `content` 仍被接受，甚至會執行工具 | 先檢查原始型別，再執行工具；新增 6 種異常回應的測試 |
| 第二輪：網頁服務查不到 DNS 時仍放行 | 改為直接拒絕 |
| 第二輪：照根目錄設定環境變數後，Docker 版會連錯模型網址 | `final/README.md` 加上 `unset AGENT_API_URL` |
| 第三輪：帶有多餘欄位的呼叫，參數仍會寫進紀錄 | 參數的欄位與型別完全符合才寫入，否則只記長度 |
| 第三輪：缺少 `type`、同一輪 `id` 重複、`arguments` 不是文字的呼叫仍被接受 | 一律視為 `model_error`，不執行工具 |
| 第三輪：用正則表達式去除 HTML 標籤，會誤刪「1 < 2」這類內文 | 改用標準函式庫的 `HTMLParser` |
| 第三輪：控制實驗沒有核對每一組的結果順序 | 逐組核對，不符合就中止 |

另外由 Claude Code 自己在檢查示範輸出時發現：模型會編出 `http_get` 沒有回傳的網頁內容，原因是前 300 字幾乎都是 CSS，已改為先把 HTML 轉成文字。

### 執行紀錄中的觀察

- **Week 2**：第二次呼叫不帶 `tools`，模型只能根據回填的 `status_code` 與 `body_summary` 作答，回覆內容確實是在描述抓到的 HTML。
- **Week 3**：5 次執行中，前 4 次在第 1 輪一次要求兩個 `http_get`（`messages 1 -> 4`）後，第 2 輪就回答；第 5 次在第 2 輪又要求一次工具。前 4 次對應講義「一次回兩筆 tool_calls 會是 1 -> 4」的說明。這也說明迴圈的停止條件必須是「沒有 `tool_calls`」，不能預設固定幾步。
- **Week 4**：失敗組的下一輪回應寫出「`notes.txt` 文件不存在」，證明 `file_not_found` 的回填確實傳到了模型；成功組讀到檔案後就直接收尾，沒有多呼叫工具。
- **Week 5**（指 commit `ffe832d` 的舊版 `trace.jsonl`，現已由講義的四個固定測試取代）：越權那次執行的下一輪回應提到路徑超出工作空間，證明拒絕原因傳到了模型；第 4 次執行則可以從 trace 看出，失敗來源是模型輸出，不是工具或網路。
- **Week 6**：第一版示範的停止原因是 `no_tool_calls`，但任務沒有做完。這說明停止條件只代表「模型不再要求工具」，不代表任務完成。

## 4. 接受或修改的理由

- **Week 3、Week 4 採用講義原文**：老師只要求繳交 `.py`，我要求照著講義完成。直接採用原文，方便逐行對照理解，是 AI 提出的理由。
- **Week 2 的擴寫（以下為 AI 提出的理由）**：AI 加入金鑰檢查與自動紀錄，因為它能直接產生講義要求的四步驟對話紀錄，而且沒有設定金鑰時不會送出請求，紀錄裡也不會寫入 Authorization。
- **`week4_make_log.py`**：老師要求成功與失敗寫成一個檔案；這支程式依講義第 5、7、8 節的方法產生 log，任何人都能用同一個指令重現。
- **改用本機 Ollama 模型**：NVIDIA 帳戶尚待驗證，經老師同意採用替代方案；課程程式不修改，只在執行期間替換網址與模型，並在每份 log 標明實際使用的模型。
- **Week 5 的設計（舊版 `week5_trace_guard.py`，以下為 AI 提出的理由）**：把 `dispatch` 拆成 `check` 與 `execute`，讓 dry-run 與正式執行共用同一套檢查；檔案限制在獨立的 `workspace/`，避免讀到 repo 裡的其他檔案；失敗的第 4 次執行保留在 trace，不刪除。我看過執行結果後同意採用。
- **Week 6 的設計（12/24 的舊版，部分做法已在 12/31 修改；以下為 AI 提出的理由）**：示範任務要先讀檔案才知道有哪些網址，所以一定要跑多步；trace 記錄每一步新增的訊息，才能還原當時送出的 Request；加入 `--show`，讓沒看過程式的人也能讀懂 trace。
- **期末專題第 1 步的設計（以下為 AI 提出的理由）**：模型要跑二十幾秒，所以先回 202、在背景執行；trace 改存 SQLite，查詢時不用讀檔；SQL 一律用 `?` 帶入資料，避免 SQL injection。
- **期末專題第 2 步的設計（以下為 AI 提出的理由）**：依課程第 11、12 單元的做法手寫 JWT，沒有使用函式庫，每一行都能對照講義；角色從資料庫查，不信任 token 的內容；別人也能送任務之後，伺服器可能被利用來連內部網路，所以限制 `http_get`。
- **期末專題第 3 步的設計（以下為 AI 提出的理由）**：網頁不使用框架，方便逐行理解；所有內容以 `textContent` 顯示，避免 XSS；log 以請求編號串起請求、模型回應與工具結果，而且不記任務內容與密碼。
- **期末專題第 4 步的設計（以下為 AI 提出的理由）**：依課程第 16 單元的做法，不用 root 執行、金鑰不寫進映像、資料放在 volume；改成單一階段的 Dockerfile，因為測試在本機執行，不需要另一個測試映像。
- **期末作業（12/31）**：重複上限 2 次由我決定；「保留一次重試機會」是 AI 提出的理由，並以控制實驗驗證。README 的「觀察與缺點」由 AI 依執行紀錄撰寫。紀錄不寫入任務、訊息與檔案內容（實際欄位列在 README 的「存取限制」），是因為講義規定不可寫入完整訊息與檔案內容。
- **修改紀錄**：目前沒有自行修改 AI 產出的程式；之後的修改會補記在本檔。

## Week 1

Week 1 在 Codex、Gemini、Claude 三個 AI 工具的協助下完成。當時沒有逐項記錄各工具的分工，以下依 repo 與本機檔案整理。

**問題與上下文**：依檔案內容推定，當時請 AI 協助的項目包括：依講義 Week 1 撰寫 `week1_single_call.py`、整理觀察紀錄與驗收筆記，以及準備學校作業頁要求的繳交內容。提供的上下文是講義網址與學校作業頁的繳交要求；當時沒有 API Key，因此沒有提供給 AI。

**diff**：commit `ca1764a`（2026-11-20）是 Week 1 的完整 diff，包含 `week1_single_call.py`、`README.md`、`requirements.txt`、`.gitignore`。另有觀察紀錄、驗收筆記與輔助腳本留在本機自行練習，講義寫明不用繳交，未放進 repo。

**測試與輸出**：

| 測試 | 結果 |
|---|---|
| Python 語法檢查，以及以模擬回應檢查金鑰遮蔽、成功欄位、401、429、DNS 失敗 | 通過；README 已註明這是模擬，不是實際成功結果 |
| 不帶 Authorization 的 `curl -v` | 當時的執行環境 DNS 解析失敗（curl exit code 6），沒有取得 HTTP status，未當成 401 證據 |
| 實際呼叫 NVIDIA API | 未執行：NVIDIA 帳戶尚待驗證，沒有 API Key |

**接受或修改的理由**：

- 學校作業頁 Week 1 的繳交要求是建立 `115-backend` repo、發布 `week1_single_call.py` 並提交網址，所以先完成這些項目；沒有 API Key，因此不把模擬結果寫成實際成功。
- 模型使用 `meta/llama-3.1-8b-instruct`：這是建立檔案時講義指定的模型。講義在 2026-11-13 改為 `minimaxai/minimax-m3.1-flash`，Week 1 的程式尚未跟著更新。

