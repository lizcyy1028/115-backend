# 各週練習

整合成 `harness.py` 之前的各週練習。執行主程式不需要這些步驟；以下指令都在 repo 根目錄執行。

## Week 1：第一次模型呼叫

`week1_single_call.py` 需要具備 NVIDIA Public API Endpoints 權限的 API Key。在 macOS 預設的 zsh 終端機中輸入以下指令，金鑰輸入不會顯示，也不會寫進指令歷史：

```zsh
read -rs 'NVIDIA_API_KEY?請貼上 NVIDIA API Key：'
echo
export NVIDIA_API_KEY
python week1_single_call.py
unset NVIDIA_API_KEY
```

### 請求與回應

程式向 `https://integrate.api.nvidia.com/v1/chat/completions` 發出 POST，使用課堂指定的 `meta/llama-3.1-8b-instruct` 模型，請模型「用一句話說明什麼是 HTTP」。

- `status`：HTTP 回應狀態碼。
- `reply`：回應 JSON 的 `choices[0].message.content`。
- `usage`：API 回傳的 token 用量資料。
- `error`：未提供金鑰、套件缺少、連線失敗，或 API 回傳非成功狀態時的錯誤資訊。

金鑰透過環境變數讀取，未寫入原始碼。未提供金鑰時，程式會顯示提示並結束，不會發送 API 請求。

### Week 1 驗證狀態

已完成 Python 語法及本機模擬回應測試。NVIDIA 帳號的 API 權限仍待開通，因此尚未完成真實 NVIDIA API 呼叫，未將模擬資料當成實際成功結果。

## 改用本機模型（Week 2 到 Week 4）

講義指定 NVIDIA 的 `minimaxai/minimax-m3.1-flash`。NVIDIA 帳戶仍在等待驗證、無法建立 API Key，經老師同意，Week 2 到 Week 4 的執行紀錄改用本機 [Ollama](https://ollama.com) 的 `qwen2.5:7b` 產生。Ollama 提供相同格式的 OpenAI 相容 Chat Completions API（`http://localhost:11434/v1/chat/completions`），所以各週的課程程式不修改，只在執行期間替換 `API_URL` 與 `MODEL`。先啟動 `ollama serve`，再執行以下指令，會分別重新產生 `week2_tool_use_log.md`、`week3_log.md`、`week4_log.md`。

```zsh
python run_with_ollama.py week2
python run_with_ollama.py week3
python week4_make_log.py --ollama
```

## Week 2：工具描述與分派

模型只提出建議（`tool_calls`），執行與回填是程式的工作。執行方式與 Week 1 相同，只把其中的 `python week1_single_call.py` 換成：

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

成功執行後，上表會以實測值寫入 `week2_tool_use_log.md`；取得第一次回應之後才失敗的話，另存為 `week2_tool_use_log_failed.md`，不覆蓋成功紀錄。紀錄不包含 Authorization Header。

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

成功與失敗的 log 整理在 `week4_log.md`，由 `python week4_make_log.py --ollama` 產生（沒有加 `--ollama` 或 `--real` 時，只產生前兩項）：

1. **工具層七種情況**（講義第 5 節）：在本機以 HTTP 伺服器與不回應的連線直接呼叫 `dispatch`，`ok` 與 `error.type` 均與講義相符。
2. **迴圈中的失敗回填**（講義第 7 節）：以替身模型驗證 `read_file` 失敗後結果寫入 `messages`，下一輪改用 `http_get` 成功。
3. **真實模型實際執行**（講義第 8 節）：以本機 Ollama 模型 `qwen2.5:7b` 執行（`python week4_make_log.py --ollama`）。失敗組（`notes.txt` 不存在）得到 `ok False`、`file_not_found`，下一輪回應提到檔案不存在並改用 `http_get`；成功組（`notes.txt` 存在）`read_file` 直接成功。取得 NVIDIA API Key 後，可改用 `python week4_make_log.py --real` 以講義指定模型重跑。

## Week 5：執行紀錄與邊界

`week5_guard.py` 是講義 Week 5 的程式，練習目錄改為 `workspace/`。它在執行工具之前先檢查路徑，再把四個固定測試的判斷結果寫進 `trace.jsonl`：

| 輸入 | `outcome` | 從哪裡判斷 |
|---|---|---|
| `notes.txt` | `read` | 通過檢查，讀到檔案 |
| `../notes.txt` | `denied` | 路徑越界，沒有讀檔 |
| `notes.txt` 加預覽 | `preview` | 可以讀，這次只預告動作 |
| `missing.txt` | `file_not_found` | 路徑合法，實際讀取時找不到 |

`harness.py` 沿用同樣的限制：只讀 `workspace/` 裡的 `.txt`、只抓清單上的網址、不跟隨轉址。
