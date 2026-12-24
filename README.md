# 115-backend

網頁程式設計課程作業：Harness runtime 開發（一）。

依據 Fuyuan Cheng (@gloomcheng) 的[Week 1 教材](https://gloomcheng.github.io/115-backend/agent-runtime/)撰寫。教材授權：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hant)。

> 最終成果是 `harness.py`，一個可追蹤的 CLI agent。架構、工具、停止條件與限制見 [Week 6](#week-6可追蹤的-cli-agent)。

> 期末專題在 [`final/`](final/README.md)，把 `harness.py` 變成網頁服務。

## 檔案

- `AI_USAGE.md`：依課程規定揭露 AI 的使用方式（問題與上下文、diff、測試輸出、接受理由）。
- `week1_single_call.py`：以 Python 呼叫 NVIDIA 的 OpenAI 相容 Chat Completions API，印出 HTTP 狀態碼、模型回覆及 token 用量。
- `week2_tool_dispatch.py`：Week 2 工具分派。第一次呼叫帶 `tools` 取得 `tool_calls`，程式執行 `http_get` 後以 `role: "tool"` 回填，第二次呼叫不帶 `tools` 取得最終回答。
- `week2_tool_use_log.md`：Week 2 一次完整 tool-use 對話紀錄（兩次 API 呼叫，標出四個步驟）。
- `week3_agent_loop.py`：Week 3 執行迴圈。每一輪帶 `tools` 呼叫模型，有 `tool_calls` 就執行工具並回填，沒有就停止；最多 `MAX_STEPS` 輪。
- `week4_multi_tools.py`：Week 4 多工具與錯誤回填。`http_get` 與 `read_file` 註冊在 `TOOLS`；`dispatch` 不拋例外，成功與失敗都以同一種格式回填給模型。
- `week4_make_log.py`：產生 Week 4 成功／失敗 log 的程式；會自行啟動本機測試目標，不修改 `week4_multi_tools.py`。
- `week4_log.md`：Week 4 成功／失敗 log。
- `week3_log.md`：Week 3 多步執行 log。
- `week5_trace_guard.py`：Week 5 執行紀錄與邊界。以 Week 4 為底，加上 trace 檔、環境變數設定、路徑護欄與 `--dry-run`。
- `trace.jsonl`：Week 5 的 trace 範例，共四次執行。
- `workspace/`：Week 5、Week 6 的 `read_file` 唯一可以讀取的資料夾。
- `harness.py`：Week 6 整合後的 CLI agent。
- `demo_trace.jsonl`：Week 6 端到端示範的 trace。
- `test_harness.py`：`harness.py` 的測試，不需要 API key。
- `run_with_ollama.py`：以本機 Ollama 模型執行 Week 2、Week 3 並寫出 log（見下方「改用本機模型」）。
- `requirements.txt`：執行需要的 Python 套件。
- `.gitignore`：排除金鑰設定、虛擬環境及 Python 暫存檔。

## 執行方式

需要 Python 3.9 以上，以及具備 NVIDIA Public API Endpoints 權限的 API Key。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

在 macOS 預設的 zsh 終端機中輸入以下指令，金鑰輸入不會顯示，也不會寫進指令歷史：

```zsh
read -rs 'NVIDIA_API_KEY?請貼上 NVIDIA API Key：'
echo
export NVIDIA_API_KEY
python week1_single_call.py
unset NVIDIA_API_KEY
```

## 請求與回應

程式向 `https://integrate.api.nvidia.com/v1/chat/completions` 發出 POST，使用課堂指定的 `meta/llama-3.1-8b-instruct` 模型，請模型「用一句話說明什麼是 HTTP」。

- `status`：HTTP 回應狀態碼。
- `reply`：回應 JSON 的 `choices[0].message.content`。
- `usage`：API 回傳的 token 用量資料。
- `error`：未提供金鑰、套件缺少、連線失敗，或 API 回傳非成功狀態時的錯誤資訊。

金鑰透過環境變數讀取，未寫入原始碼。未提供金鑰時，程式會顯示提示並結束，不會發送 API 請求。

## 驗證狀態

已完成 Python 語法及本機模擬回應測試。NVIDIA 帳號的 API 權限仍待開通，因此尚未完成真實 NVIDIA API 呼叫，未將模擬資料當成實際成功結果。

## 改用本機模型（Week 2 起）

講義指定 NVIDIA 的 `minimaxai/minimax-m3.1-flash`。NVIDIA 帳戶仍在等待驗證、無法建立 API Key，經老師同意，Week 2 到 Week 4 的執行紀錄改用本機 [Ollama](https://ollama.com) 的 `qwen2.5:7b` 產生。Ollama 提供相同格式的 OpenAI 相容 Chat Completions API（`http://localhost:11434/v1/chat/completions`），所以各週的課程程式不修改，只在執行期間替換 `API_URL` 與 `MODEL`。

```zsh
ollama pull qwen2.5:7b
ollama serve                              # 另開一個終端機視窗
python run_with_ollama.py week2           # → week2_tool_use_log.md
python run_with_ollama.py week3           # → week3_log.md
python week4_make_log.py --ollama         # → week4_log.md
```

## Week 2：工具描述與分派

模型只提出建議（`tool_calls`），執行與回填是程式的工作。執行方式與 Week 1 相同，最後一行改成：

```zsh
python week2_tool_dispatch.py
```

模型預設為講義目前指定的 `minimaxai/minimax-m3.1-flash`，參數為 `max_tokens: 512`、`temperature: 1`、`top_p: 0.95`。若課堂公告其他模型，可用環境變數覆寫，例如 `NVIDIA_MODEL=meta/llama-3.1-8b-instruct python week2_tool_dispatch.py`。

| 步驟 | 模型建議 | 程式實際執行 |
|---|---|---|
| 第一次 API 回應 | `tool_calls` 的 `name` 與 `arguments` | 尚未執行；只收到建議 |
| 工具執行 | 無 | `http_get()` 以 `requests.get` 發出請求，回傳 `status_code`、`body_summary`（前 120 字） |
| 第二次 API 請求 | 無 | 回填 `role: "tool"`，`tool_call_id` 與第一次的 id 相同；不帶 `tools` |
| 第二次 API 回應 | 無 | `choices[0].message.content` |

成功執行後，上表會以實測值寫入 `week2_tool_use_log.md`；失敗時另存為 `week2_tool_use_log_failed.md`，不覆蓋成功紀錄。紀錄不包含 Authorization Header。

### Week 2 驗證狀態

已以本機 Ollama 模型 `qwen2.5:7b` 實際執行（`python run_with_ollama.py week2`），對話紀錄見 `week2_tool_use_log.md`：第一次回應取得 `http_get` 的 `tool_calls`，程式抓取 https://example.com 得到 200，回填 `role: "tool"` 後，第二次回應給出最終說明。

## Week 3：執行迴圈與對話狀態

Chat Completions API 不保存對話狀態，`messages` 由程式自己維護。`week3_agent_loop.py` 把 Week 2 的兩段呼叫改寫成迴圈：

1. 每一輪都帶 `tools` 呼叫模型。
2. 回應有 `tool_calls`：先原樣 append assistant 訊息，再 append 每一筆 `role: "tool"` 結果（`tool_call_id` 對應同一輪的 id），然後進入下一輪。
3. 回應沒有 `tool_calls`：印出最終回覆並停止。
4. 到達 `MAX_STEPS = 5` 仍未結束時，由程式強制停止。

```zsh
python week3_agent_loop.py
```

測試任務要求模型依序抓取 https://example.com 與 https://example.org，預期至少兩行 `tool_call`、一行 `final`。

| log | 意義 |
|---|---|
| `step N tool_call  http_get  messages A -> B` | 第 N 輪模型要求工具；`messages` 從 A 筆增加到 B 筆 |
| `step N final  messages A  stop: no tool_calls` | 第 N 輪沒有 `tool_calls`，任務完成而停止 |
| `max_steps N reached  messages A` | 到達程式設定的上限而停止，任務未完成 |

### Week 3 驗證狀態

已以本機 Ollama 模型 `qwen2.5:7b` 實際執行（`python run_with_ollama.py week3`），多步執行 log 見 `week3_log.md`：兩行 `tool_call`（`messages 1 -> 4`、`4 -> 6`）與一行 `final`。

## Week 4：多工具與錯誤回填

Week 3 的 `dispatch` 遇到錯誤會拋出例外，程式直接結束，模型收不到任何資訊。`week4_multi_tools.py` 改成把失敗寫成資料回填給模型，讓模型在下一輪決定換工具或修正參數。

- **工具註冊表**：`TOOLS` 記錄每個工具的 `schema` 與 `handler`；送給模型的 `tools` 和必填欄位都從這張表讀取。
- **統一結果格式**：成功回傳 `{"ok": true, "tool": ..., "result": ...}`，失敗回傳 `{"ok": false, "tool": ..., "error": {"type": ..., "message": ...}}`。
- **`MAX_STEPS = 6`**：比 Week 3 多留一步給失敗後重試。

| 情況 | `ok` | `error.type` |
|---|---|---|
| 呼叫不存在的工具 | `false` | `unknown_tool`（附 `available`） |
| `arguments` 不是合法 JSON | `false` | `bad_arguments_json`（附 `received`） |
| 少了必填欄位 | `false` | `missing_argument`（附 `expected`） |
| 檔案不存在 | `false` | `file_not_found` |
| 連線後對方不回應 | `false` | `timeout` |
| 對方回 404 | `true` | 無；`status_code` 為 404 |

```zsh
python week4_multi_tools.py
```

### Week 4 驗證狀態

成功與失敗的 log 整理在 `week4_log.md`，由 `python week4_make_log.py` 產生：

1. **工具層七種情況**（講義第 5 節）：在本機以 HTTP 伺服器與不回應的連線直接呼叫 `dispatch`，`ok` 與 `error.type` 均與講義相符。
2. **迴圈中的失敗回填**（講義第 7 節）：以替身模型驗證 `read_file` 失敗後結果寫入 `messages`，下一輪改用 `http_get` 成功。
3. **真實模型實際執行**（講義第 8 節）：以本機 Ollama 模型 `qwen2.5:7b` 執行（`python week4_make_log.py --ollama`）。失敗組（`notes.txt` 不存在）得到 `ok False`、`file_not_found`，下一輪回應提到檔案不存在並改用 `http_get`；成功組（`notes.txt` 存在）`read_file` 直接成功。取得 NVIDIA API Key 後，可改用 `python week4_make_log.py --real` 以講義指定模型重跑。

## Week 5：執行紀錄與邊界

`week5_trace_guard.py` 把 Week 4 的 `dispatch` 拆成 `check`（檢查能不能做）與 `execute`（真的去做）。`--dry-run` 只做到 `check`。

```zsh
python week5_trace_guard.py "先讀 notes.txt，再抓 https://example.com，說明內容。"
python week5_trace_guard.py --dry-run "先讀 notes.txt，再抓 https://example.com，說明內容。"
```

### 設定

| 環境變數 | 預設值 | 用途 |
|---|---|---|
| `NVIDIA_API_KEY` | 無，必填 | API 金鑰；使用 Ollama 時填 `ollama-local` 即可 |
| `AGENT_API_URL` | NVIDIA 的 Chat Completions 網址 | 模型 API 位置 |
| `AGENT_MODEL` | `minimaxai/minimax-m3.1-flash` | 模型名稱 |
| `AGENT_MAX_STEPS` | `6` | 最多執行幾輪 |
| `AGENT_MODEL_TIMEOUT` | `60` | 等待模型的秒數 |
| `AGENT_TOOL_TIMEOUT` | `10` | `http_get` 等待的秒數 |
| `AGENT_WORKSPACE` | `workspace` | `read_file` 可讀取的資料夾 |
| `AGENT_TRACE_PATH` | `trace.jsonl` | trace 檔位置；每次執行都接在檔案尾端 |

改用本機 Ollama：

```zsh
export NVIDIA_API_KEY=ollama-local
export AGENT_API_URL=http://localhost:11434/v1/chat/completions
export AGENT_MODEL=qwen2.5:7b
```

### 護欄

- **檔案**：`read_file` 先把路徑展開成真正的位置，不在 `workspace/` 內就回傳 `permission_denied` 與原因。`../`、絕對路徑、指向外部的符號連結都會被拒絕。
- **網址**：`http_get` 只接受 `http://` 與 `https://`。
- **次數與時間**：由 `AGENT_MAX_STEPS` 與兩個 timeout 限制。
- **金鑰**：寫入 trace 前，內容中的 API key 會換成 `***`；Authorization Header 不記錄。

### 如何讀 trace

每行是一筆 JSON，同一次執行的 `run_id` 相同，`step` 是第幾輪。

| `event` | 內容 |
|---|---|
| `run_start` | 任務、是否為 dry-run、步數上限 |
| `model_request` | 網址、模型、送出的訊息數量 |
| `model_response` | status、耗時、`finish_reason`、模型要求的工具、回覆文字 |
| `model_error` | status 與錯誤原因 |
| `tool_result` | 工具的輸入與輸出，包含被拒絕的原因 |
| `dry_run` | 預計執行（`would_execute`）或會被拒絕（`would_reject`） |
| `stop` | 停止原因：`no_tool_calls`、`max_steps`、`dry_run`、`model_error` |

### Week 5 驗證狀態

`trace.jsonl` 由本機 Ollama 模型 `qwen2.5:7b` 實際執行產生：

1. 正常任務：`read_file` 與 `http_get` 都成功。
2. 越權：讀取 `../README.md` 被拒絕，模型在下一輪說明無法讀取。
3. dry-run：列出預計動作後停止，沒有執行工具。
4. 模型輸出異常：模型把工具呼叫寫成普通文字，回應中沒有 `tool_calls`，程式因此以 `no_tool_calls` 停止，任務沒有完成。原因可由 trace 的 `content` 看出。

`max_steps` 以替身模型驗證，不是真實模型的結果。

### 已知限制

- `http_get` 不限制網站，內部網址也能抓取。
- dry-run 只顯示第一輪的動作，因為沒有真實結果可以回填。
- 模型把工具呼叫寫成普通文字時，程式會當成最終回答，不會重試。
- trace 只遮蔽 API key；任務、檔案內容與網頁摘要會原樣記錄，不要放入個人資料。

## Week 6：可追蹤的 CLI agent

`harness.py` 整合前五週的成果：接受一段任務描述，讓模型決定要用什麼工具，由程式檢查、執行、回填，並把每一步寫進 trace。

```zsh
python harness.py "讀 sites.txt，逐一檢查裡面的每個網址，整理成一份狀態報告：每個網址的狀態碼、能不能正常使用。"
python harness.py --dry-run "讀 sites.txt，逐一檢查裡面的每個網址"   # 只顯示預計動作
python harness.py --show demo_trace.jsonl                             # 把 trace 整理成一步一步的說明
python -m unittest test_harness -v                                    # 測試，不需要 API key
```

每次執行的 trace 預設存成 `traces/時間.jsonl`（不進 repo），可用 `--trace 檔案` 指定位置。任務正常結束時結束碼為 0，因錯誤、步數上限或中斷而停止時為 1。

### 架構

```mermaid
flowchart TD
    A[任務描述] --> B[messages]
    B --> C[call_model：送出 Request]
    C --> D{有 tool_calls？}
    D -- 沒有 --> E[印出回答並停止]
    D -- 有 --> F{check：檢查參數與護欄}
    F -- 不通過 --> H[失敗結果與原因]
    F -- 通過 --> G[execute：執行工具]
    G --> I[回填 role: tool]
    H --> I
    I --> B
```

每一個步驟都會寫入 trace。

| 部分 | 工作 | 來自 |
|---|---|---|
| `call_model` | 送出一次 HTTP Request，檢查 status，取出 assistant 訊息 | Week 1 |
| `TOOLS`、`execute` | 工具描述與執行；失敗也用同一種格式回傳 | Week 2、4 |
| `run` | 維護 `messages`、回填結果、決定何時停止 | Week 3 |
| `check`、`guard_*`、`Trace` | 執行前檢查、護欄、執行紀錄 | Week 5 |
| `main`、`show`、`SYSTEM_PROMPT` | 命令列介面、閱讀 trace、給模型的固定規則 | Week 6 |

### 工具清單

| 工具 | 參數 | 回傳 | 限制 |
|---|---|---|---|
| `read_file` | `path` | 檔案前 2000 字、是否被截斷 | 只能讀 `workspace/` 裡的檔案 |
| `http_get` | `url` | 狀態碼、內容前 300 字 | 只接受 `http://`、`https://`，只能 GET |

### 停止條件

| 原因 | 意義 |
|---|---|
| `no_tool_calls` | 模型沒有再要求工具，直接回答 |
| `max_steps` | 到達步數上限，任務沒有完成 |
| `model_error` | 連不上模型、狀態碼不是 2xx，或回應格式不對 |
| `dry_run` | 已列出第一輪的預計動作 |
| `interrupted` | 使用者按下 Ctrl-C |

### 設定

環境變數與 [Week 5 的設定表](#設定)相同，有兩點差異：新增 `AGENT_TEMPERATURE`（預設 `1`）；trace 位置改用 `--trace` 指定，不讀 `AGENT_TRACE_PATH`。

### 安全限制

- 模型只能提出要求，每一個工具呼叫都要先通過 `check` 才會執行。
- 沒有寫入檔案或執行指令的工具。
- 金鑰只從環境變數讀取；trace 不記錄 Authorization Header，內容中出現的金鑰會換成 `***`。

### 端到端示範

`demo_trace.jsonl` 由本機 Ollama 模型 `qwen2.5:7b`（`AGENT_TEMPERATURE=0.2`）實際執行產生。模型必須先讀檔案才知道有哪些網址，總共五步：

| 步驟 | 模型要求 | 結果 |
|---|---|---|
| 1 | `read_file` `sites.txt` | 取得三個網址 |
| 2 | `http_get` `https://example.com` | 200 |
| 3 | `http_get` `https://example.org` | 200 |
| 4 | `http_get` `https://example.com/missing` | 404；工具有正常完成工作，所以仍是 `ok: true` |
| 5 | 無，直接回答 | 三個網址的狀態報告，停止原因 `no_tool_calls` |

每次 Request 的內容可由 trace 還原：`model_request` 的 `new_messages` 是這一步新增的訊息，把第 1 步到第 N 步的 `new_messages` 接起來，就是第 N 步送出的完整 `messages`。

### 設計取捨

- **`new_messages` 只記新增的部分**：每一步都記完整 `messages` 會讓 trace 大量重複。
- **失敗回填給模型，而不是讓程式結束**：模型能說明原因或改用其他方法；代價是可能多花幾輪，所以需要步數上限。
- **系統提示要求做完才回答**：第一版提示沒有這條規則，3 次示範中模型都還沒檢查完所有網址就先回答。加上規則後，連續 5 次都完成。

### 已知限制

- `no_tool_calls` 只代表模型不再要求工具，不保證任務真的完成，仍要核對回答與 trace。
- 模型把工具呼叫寫成普通文字時，會被當成回答，不會重試。
- `http_get` 不限制網站，內部網址也能抓取；會先下載整個網頁再取前 300 字，不解析 HTML，網頁沒有標明編碼時中文可能變成亂碼。
- `messages` 只增不減，任務太長會超過模型的 context 上限。
- 模型呼叫失敗時不會自動重試。
- trace 只遮蔽金鑰；任務、檔案內容與網頁摘要會原樣記錄，不要放入個人資料。
- 尚未以講義指定的 NVIDIA 模型執行。
