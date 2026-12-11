# Week 4 成功／失敗 log

- 產生時間：2026-12-11 16:16:26
- 產生方式：`python week4_make_log.py --ollama`
- 本機測試目標：`127.0.0.1:8000` 為 HTTP 伺服器，`127.0.0.1:8001` 接受連線但不回應。

## 1. 工具層：七種情況（講義第 5 節）

直接以固定字串呼叫 `dispatch`，不經過模型。

| 工具 | arguments | 結果 | error.type / status | 耗時 |
|---|---|---|---|---|
| `rm_rf` | `{"path": "/"}` | 失敗 `ok: false` | `unknown_tool` | 0.0s |
| `http_get` | `{"url": ` | 失敗 `ok: false` | `bad_arguments_json` | 0.0s |
| `http_get` | `{}` | 失敗 `ok: false` | `missing_argument` | 0.0s |
| `read_file` | `{"path": "notes.txt"}` | 失敗 `ok: false` | `file_not_found` | 0.0s |
| `http_get` | `{"url": "http://127.0.0.1:8000/"}` | 成功 `ok: true` | status 200 | 0.0s |
| `http_get` | `{"url": "http://127.0.0.1:8000/missing"}` | 成功 `ok: true` | status 404 | 0.0s |
| `http_get` | `{"url": "http://127.0.0.1:8001/"}` | 失敗 `ok: false` | `timeout` | 10.0s |

每一筆回填內容：

```json
{"ok": false, "tool": "rm_rf", "error": {"type": "unknown_tool", "message": "no tool named rm_rf", "available": ["http_get", "read_file"]}}
{"ok": false, "tool": "http_get", "error": {"type": "bad_arguments_json", "message": "Expecting value: line 1 column 9 (char 8)", "received": "{\"url\": "}}
{"ok": false, "tool": "http_get", "error": {"type": "missing_argument", "message": "missing: url", "expected": ["url"], "received": []}}
{"ok": false, "tool": "read_file", "error": {"type": "file_not_found", "message": "no file at notes.txt", "path": "notes.txt"}}
{"ok": true, "tool": "http_get", "result": {"status_code": 200, "body_summary": "<p>hello</p>\n"}}
{"ok": true, "tool": "http_get", "result": {"status_code": 404, "body_summary": "<!DOCTYPE HTML PUBLIC \"-//W3C//DTD HTML 4.01//EN\"\n        \"http://www.w3.org/TR/html4/strict.dtd\">\n<html>\n    <head>\n   "}}
{"ok": false, "tool": "http_get", "error": {"type": "timeout", "message": "the server accepted the connection but never answered"}}
```

## 2. 迴圈中的失敗回填（講義第 7 節，替身模型）

### 失敗後換工具成功

`call_model` 換成照劇本回應的替身模型：第 1 輪要求 `read_file`（失敗），第 2 輪要求 `http_get`（成功）。最後的 reply 是劇本中的固定文字，不是 NVIDIA 模型產生的。這一節驗證的是：失敗結果有寫進 `messages`，迴圈沒有中斷。

```text
step 1 tool_call  read_file  ok False  messages 1 -> 3
step 2 tool_call  http_get  ok True  messages 3 -> 5
model sees: [('read_file', False), ('http_get', True)]
step 3 final  messages 5  stop: no tool_calls
reply: 讀不到 notes.txt，改用 http_get 拿到 200。
```

回填給模型的 tool 結果（`role: "tool"` 的 content）：

```json
{"ok": false, "tool": "read_file", "error": {"type": "file_not_found", "message": "no file at notes.txt", "path": "notes.txt"}}
{"ok": true, "tool": "http_get", "result": {"status_code": 200, "body_summary": "<p>hello</p>\n"}}
```

## 3. 真實模型實際執行（講義第 8 節）

模型：`qwen2.5:7b`，在本機以 Ollama 執行（`http://localhost:11434/v1/chat/completions`）。講義指定的是 NVIDIA 的 `minimaxai/minimax-m3.1-flash`；NVIDIA 帳戶尚待驗證，經老師同意改用本機模型。Ollama 提供相同格式的 Chat Completions API，`week4_multi_tools.py` 未修改，只替換 `API_URL` 與 `MODEL`。

### 失敗組：notes.txt 不存在

任務：先讀 notes.txt；讀不到就抓 https://example.com，並說明兩次結果的差別。

````text
status: 200
step 1 tool_call  read_file  ok False  messages 1 -> 3
status: 200
step 2 tool_call  http_get  ok True  messages 3 -> 5
status: 200
step 3 final  messages 5  stop: no tool_calls
reply: 我已经访问了 `https://example.com`，这是返回的页面头部部分的概要：

```html
<!doctype html><html lang=en><head><meta charset=utf-8><link rel=icon href=data:,><meta name=viewport content="width=device-width, initial-scale=1">
```

请注意，由于这是一个示例 URL，实际内容可能与此不同。由于 `notes.txt` 文件不存在，我们只能查看 `https://example.com` 的内容概要。
````

回填給模型的 tool 結果（`role: "tool"` 的 content）：

```json
{"ok": false, "tool": "read_file", "error": {"type": "file_not_found", "message": "no file at notes.txt", "path": "notes.txt"}}
{"ok": true, "tool": "http_get", "result": {"status_code": 200, "body_summary": "<!doctype html><html lang=en><head><meta charset=utf-8><link rel=icon href=data:,><meta name=viewport content=\"width=dev"}}
```

### 成功組：notes.txt 存在

任務：先讀 notes.txt；讀不到就抓 https://example.com，並說明兩次結果的差別。

````text
status: 200
step 1 tool_call  read_file  ok True  messages 1 -> 3
status: 200
step 2 final  messages 3  stop: no tool_calls
reply: 文件 notes.txt 读取成功，其内容如下：
```
Week 4 測試筆記：這個檔案存在，read_file 應該成功。
```

由于文件读取成功，因此我们将不会进行 https://example.com 的 URL 请求。如果您需要抓取该 URL 或比较两个文件的内容，请告知我。
````

回填給模型的 tool 結果（`role: "tool"` 的 content）：

```json
{"ok": true, "tool": "read_file", "result": {"path": "notes.txt", "text": "Week 4 測試筆記：這個檔案存在，read_file 應該成功。\n"}}
```
