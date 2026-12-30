# 115-backend：Agent Runtime

網頁程式設計期末作業：把六週的成果整合成一套命令列 agent。啟動一次 `harness.py`，它就會呼叫模型、執行模型要求的工具、把結果回填給模型，並記錄每一步。

依據 Fuyuan Cheng (@gloomcheng) 的[「從模型 API 到執行迴圈：六週實作」](https://gloomcheng.github.io/115-backend/agent-runtime/)撰寫。教材授權：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hant)。

## 快速開始

需要 Python 3.9 以上。

### 1. 下載並安裝套件

```zsh
git clone https://github.com/lizcyy1028/115-backend.git
cd 115-backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

### 不需要模型的快速檢查

還沒準備模型時，可以先用這三個指令檢查成果，不需要金鑰，約 1 分鐘：

```zsh
python3 harness.py --show demo.jsonl
python3 compare_repeat.py
python3 -m unittest test_harness
```

依序會看到：真實模型執行示範任務的紀錄（讀檔失敗後改抓網頁）、自己的設計在不同上限下的比較，以及 18 個測試的結果。

### 2. 準備模型

NVIDIA 帳戶尚待驗證，經老師同意，本 repo 用本機的 [Ollama](https://ollama.com) 執行模型。安裝 Ollama 後，在**另一個終端機視窗**啟動服務，並讓它保持開著（如果顯示 port 已被使用，代表服務已經在執行）：

```zsh
ollama serve
```

回到原本的視窗，下載模型（約 4.7 GB，只需要一次）並設定環境變數：

```zsh
ollama pull qwen2.5:7b
export NVIDIA_API_KEY=ollama-local
export AGENT_API_URL=http://localhost:11434/v1/chat/completions
export AGENT_MODEL=qwen2.5:7b
export AGENT_TEMPERATURE=0.2
```

已經有 NVIDIA API Key 的話，只要設定 `NVIDIA_API_KEY`，其他使用預設值，就會呼叫講義指定的 `minimaxai/minimax-m3.1-flash`。這個模型尚未實際測試過。

### 3. 執行

```zsh
python3 harness.py --trace traces/my_demo.jsonl "Read missing.txt first. If it fails, fetch https://example.com/ and explain both results."
```

模型會先讀一份不存在的筆記，看到失敗後，下一輪才改抓網頁：

````text
step 1  read_file {"path":"missing.txt"}  → 失敗 file_not_found：no file at missing.txt
step 2  http_get {"url":"https://example.com/"}  → 成功 status 200

訪問 `https://example.com/` 成功，狀態碼為 200，返回的網頁內容摘要如下：
```
Example Domain
This domain is for use in documentation examples without needing permission.
This is not a service; avoid relying on it for testing and monitoring purposes.
```

由於 `missing.txt` 不存在，因此無法讀取其內容。

step 3  停止：no_tool_calls
````

把紀錄整理成一步一步的說明：

```zsh
python3 harness.py --show traces/my_demo.jsonl
```

只預覽工具動作，不執行：

```zsh
python3 harness.py --dry-run --trace traces/preview.jsonl "Read notes.txt once and report the planned action."
```

執行測試（使用替身模型，不需要金鑰）：

```zsh
python3 -m unittest test_harness -v
```

不加 `--trace` 時，紀錄會寫進 `demo.jsonl`，並覆寫裡面原本的示範紀錄。

## 六週的功能在哪裡

行號指 [`demo.jsonl`](demo.jsonl) 的第幾行，也就是上面那個任務的執行紀錄。

| 週次 | `harness.py` 的部分 | 在紀錄裡看什麼 |
|---|---|---|
| 1．模型 API | `call_model`、`read_reply` | 第 2 行送出請求，第 3 行 `status` 200 |
| 2．工具分派 | `TOOLS`、`execute` | 第 3 行模型要求 `read_file`，第 4 行是程式執行的結果 |
| 3．多輪對話 | `run` | `message_count` 由第 2 行的 2 增加到第 5 行的 4，新增的是 `assistant`、`tool` |
| 4．多工具與錯誤回填 | `ok`、`fail` | 第 4 行 `file_not_found` → 第 6 行模型改要求 `http_get` → 第 7 行 200 |
| 5．紀錄與限制 | `Trace`、`check`、`guard_*` | 每一行；預覽見 [`records/preview.jsonl`](records/preview.jsonl)，拒絕見 [`trace.jsonl`](trace.jsonl) 第 2 行 |
| 6．整合與延伸 | `main`、`check_repeat` | 第 10 行停止原因；延伸見下一節 |

第 4 行與第 6 行的 `step` 不同，證明模型是**看到失敗之後**才換工具，不是一開始就同時要求兩個。

## 自己的設計：限制重複呼叫

**問題**：`MAX_STEPS` 只限制整個任務的輪數，管不到模型反覆要求同一份檔案。每重讀一次，同樣的內容就會再回填一次，之後的每次請求也都要再送一次。

**做法**：同一個工具加同樣的參數，最多執行 2 次；第 3 次不執行，回傳 `repeated_call`，請模型使用已經拿到的結果。程式是 `same_call_key` 與 `check_repeat`，上限由 `AGENT_MAX_SAME_CALLS` 設定，0 表示不限制。依序讀兩份不同的檔案不受影響；`a.txt` 與 `./a.txt` 視為同一份。

### 用真實模型比較

同一個任務，要求模型讀 `notes.txt` 之後再重讀兩次（這是為了測試規則而設計的任務）：

```zsh
AGENT_MAX_SAME_CALLS=0 python3 harness.py --trace traces/before.jsonl "Read notes.txt. Then read notes.txt again two more times to double-check, and report its content."
AGENT_MAX_SAME_CALLS=2 python3 harness.py --trace traces/after.jsonl "Read notes.txt. Then read notes.txt again two more times to double-check, and report its content."
```

| 紀錄 | 修改前 [`repeat_before.jsonl`](records/repeat_before.jsonl) | 修改後 [`repeat_after.jsonl`](records/repeat_after.jsonl) |
|---|---|---|
| 第 1 行 `max_same_calls` | 0 | 2 |
| 第 4、5 行：第 1、2 次讀檔 | `"ok": true` | `"ok": true` |
| **第 6 行：第 3 次讀檔** | **`"ok": true`** | **`"ok": false`、`"error": "repeated_call"`** |

**看第 6 行就能分辨修改前後。**

### 為什麼是 2 次

模型的回應有隨機性，所以再用替身模型做控制實驗：呼叫的規則固定，只改上限。執行 `python3 compare_repeat.py` 可以重現（紀錄寫進 `traces/`），這裡的數字來自 [`records/`](records) 的 `reread_*` 與 `retry_*`。

實驗一：連續要求同一份長筆記 4 次（單位是字元，`messages` 以 JSON 計算）

| 上限 | 實際讀檔次數 | 工具結果合計 | 最後一輪 `messages` | 每一輪 `messages` 合計 |
|---|---:|---:|---:|---:|
| 不限制 | 4 | 4464 | 5821 | 15145 |
| 1 | 1 | 1584 | 2842 | 9187 |
| **2** | **2** | **2544** | **3835** | **12166** |

實驗二：第一次抓網頁逾時，第二次正常

| 上限 | 工具結果 | 有沒有拿到網頁 |
|---|---|---|
| 不限制 | `timeout` → 成功 | 有 |
| 1 | `timeout` → `repeated_call` | **沒有** |
| **2** | `timeout` → 成功 | 有 |

上限 1 最省，但會擋掉合理的重試。上限 2 讓最後一輪送出的 `messages` 少了約 34%，每一輪合計少了約 20%，又保留一次重試的機會。這兩個實驗只支持「2 比 1 和不限制更適合這種情況」，不代表 2 對所有任務都最好；字元數也不等於實際的 token 數。

**代價**：`repeated_call` 的整筆結果是 156 字元，所以檔案很短時（例如 `notes.txt`）不會比較省，效果只出現在較長的內容。

### 觀察與缺點

- **內容不會變的檔案，讀一次就夠**：用真實模型把上面的任務改成上限 1，第 2 次讀檔就被拒絕（[`records/repeat_limit1.jsonl`](records/repeat_limit1.jsonl) 第 5 行），模型仍然正確說出筆記內容。
- **留第 2 次是為了失敗**：差別出現在第一次逾時的時候，上限 1 沒有機會再試，上限 2 可以。
- **失敗也會用掉次數**：如果連續兩次都逾時，第 3 次會被拒絕，即使從來沒有成功過。
- **不適合內容會改變的網頁**：在同一個任務裡需要反覆查看同一個網址時，第 3 次會被擋下，要調高 `AGENT_MAX_SAME_CALLS`。

## 工具

| 工具 | 參數 | 回傳給模型 | 限制 |
|---|---|---|---|
| `read_file` | `path` | 檔案前 2000 字、是否被截斷 | 只能讀 `workspace/` 裡的 `.txt` |
| `http_get` | `url` | 狀態碼、網頁文字的前 300 字（只解析原始碼的前 20,000 字）、是否被截斷 | 網址必須與允許清單完全相同，不跟隨轉址 |

工具失敗時程式不會中斷，而是把錯誤類型與原因回填給模型，由模型決定下一步。

## 架構

```mermaid
flowchart TD
    A[任務描述] --> B[messages]
    B --> C[call_model：送出 Request]
    C --> D{有 tool_calls？}
    D -- 沒有 --> E[印出回答並停止]
    D -- 有 --> F{check、check_repeat：檢查參數、護欄與重複次數}
    F -- 不通過 --> H[失敗結果與原因]
    F -- 通過 --> G[execute：執行工具]
    G --> I[回填 role: tool]
    H --> I
    I --> B
```

每一個步驟都會寫入 trace。

## 設定

| 環境變數 | 預設值 | 用途 |
|---|---|---|
| `NVIDIA_API_KEY` | 無，必填 | API 金鑰；使用 Ollama 時填 `ollama-local` 即可 |
| `AGENT_API_URL` | NVIDIA 的 Chat Completions 網址 | 模型 API 位置 |
| `AGENT_MODEL` | `minimaxai/minimax-m3.1-flash` | 模型名稱 |
| `AGENT_TEMPERATURE` | `1` | 回答的隨機程度 |
| `AGENT_MAX_STEPS` | `6` | 最多執行幾輪 |
| `AGENT_MAX_SAME_CALLS` | `2` | 同一個呼叫最多執行幾次，0 表示不限制 |
| `AGENT_MODEL_TIMEOUT` | `60` | 等待模型的秒數 |
| `AGENT_TOOL_TIMEOUT` | `10` | `http_get` 等待的秒數 |
| `AGENT_WORKSPACE` | repo 裡的 `workspace` | `read_file` 可讀取的資料夾 |
| `AGENT_ALLOWED_URLS` | `https://example.com/` | `http_get` 可抓取的網址，用空白分隔 |

## 存取限制

- **檔案**：先把路徑展開成真正的位置，再檢查是否在 `workspace/` 內。指向外部的相對路徑、絕對路徑與符號連結都會被拒絕，不會讀檔。
- **網址**：只允許清單上的網址，也不跟隨轉址。
- **沒有寫入檔案或執行指令的工具。**
- **`--dry-run`**：一樣要通過以上檢查，但不執行工具。模型仍會收到任務。
- **紀錄**：不寫入金鑰、請求標頭、任務、訊息、檔案內容、網頁內容與 API 的錯誤原文。會寫入的是時間、執行編號、設定的上限、呼叫編號、模型名稱、模型 API 與工具的網址（去掉帳號密碼與 `?` 之後的部分）、工具名稱、檔案路徑、狀態碼、錯誤類型與說明、時間與長度。參數的欄位或型別不符合工具的規定時，只記長度。

[`trace.jsonl`](trace.jsonl) 是 Week 5 的四個固定測試，由 `python3 week5_guard.py` 產生。**第 2 筆 `../notes.txt` 在讀檔前就被拒絕**；第 4 筆 `missing.txt` 路徑合法，實際讀取時才發現檔案不存在。

## 停止條件

| 原因 | 意義 |
|---|---|
| `no_tool_calls` | 模型沒有再要求工具，直接回答 |
| `max_steps` | 到達步數上限，任務沒有完成 |
| `timeout` | 等待模型逾時 |
| `model_error` | 連不上模型、狀態碼不是 2xx，或回應是空的、格式不對 |
| `dry_run` | 已列出第一輪的預計動作 |
| `interrupted` | 使用者按下 Ctrl-C |
| `crashed` | 程式本身發生錯誤 |

正常結束（`no_tool_calls`、`dry_run`）的結束碼是 0，指令用法錯誤是 2，其他是 1。

**模型逾時與工具逾時不同**：模型逾時會直接停止，因為沒有收到回應，`status` 是 `null`，見 [`records/timeout.jsonl`](records/timeout.jsonl) 第 3 行。工具逾時只是一筆失敗的 `tool_result`，模型看到後可以再試，見 [`records/retry_limit2.jsonl`](records/retry_limit2.jsonl)。

## 已知限制

- `no_tool_calls` 只代表模型不再要求工具，不保證任務真的完成，仍要核對回答與紀錄。
- 「先看到失敗，再改用其他工具」是靠系統提示要求模型做到的，程式沒有強制；換模型時要重新確認。
- 模型把工具呼叫寫成普通文字時，會被當成回答，不會重試。
- 模型仍可以用不同的參數讀到相同的內容，重複限制無法發現，例如兩份內容一樣的檔案，或是在不分大小寫的磁碟（macOS 的預設）上用 `NOTES.txt` 讀 `notes.txt`。
- dry-run 只顯示第一輪的動作，因為沒有真實結果可以回填。
- 回答仍要對照工具結果檢查。早期版本的 `http_get` 直接回傳 HTML 的前 300 字，幾乎都是 CSS，模型有時會憑記憶編出後面的網頁內容；改成先轉成文字、並標明是否截斷之後，連續 5 次都沒有再發生，但不能保證不會。
- `messages` 只增不減，任務太長會超過模型的 context 上限。
- `qwen2.5:7b` 的回答偶爾會夾雜簡體中文。

## AI 協作

我負責選定自己的設計與上限、決定專題的形式、提供作業要求與老師的指示，並要求檢查和測試後才繳交。程式與文件由 AI（Claude Code）依這些要求協助撰寫，再由另一個 AI（Codex）審查。我的決定與參與、AI 協助的範圍、實際執行的測試、審查找到的問題與採用的理由，完整寫在 [`AI_USAGE.md`](AI_USAGE.md)。

## 檔案

| 檔案 | 內容 |
|---|---|
| `harness.py`、`test_harness.py` | 整合六週功能的主程式與測試 |
| `compare_repeat.py` | 自己的設計的控制實驗 |
| `workspace/` | 自編的測試資料 |
| `demo.jsonl`、`trace.jsonl` | Week 6 示範任務與 Week 5 固定測試的紀錄 |
| `records/` | 預覽、逾時與自己的設計的紀錄 |
| `week1_single_call.py` 到 `week5_guard.py` | 各週練習，說明與執行紀錄見 [`docs/weekly.md`](docs/weekly.md) |
| [`final/`](final/README.md) | 作業要求以外的延伸：把 `harness.py` 變成網頁服務 |
