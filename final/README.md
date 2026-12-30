# 延伸：可追蹤的 Agent 服務

> 這是作業要求以外的延伸。期末作業的主要成果是 repo 根目錄的 [`harness.py`](../README.md)。

把 Week 6 的 `harness.py` 變成網頁服務：使用者登入後送出任務，模型在背景執行，每一步都存進資料庫，在網頁上可以看到模型要求了什麼、工具回了什麼、為什麼停下來。

| 課程要求 | 對應的部分 |
|---|---|
| API | `main.py`：FastAPI |
| 資料庫 | `database.py`：SQLite，`users`、`runs`、`events` 三張表 |
| 認證 | `auth.py`：密碼雜湊、JWT、401 與 403 |
| 部署 | `Dockerfile`、`compose.yaml`：在自己的電腦上以 Docker 執行 |
| log | `logs.py`：一行一筆 JSON，以請求編號串起來 |
| 說明一個錯誤是怎麼查到的 | 見[怎麼查到錯誤](#怎麼查到錯誤) |

## 執行方式

以下指令都在 repo 根目錄執行，服務網址是 http://localhost:8000 。

**先準備模型**：安裝 [Ollama](https://ollama.com)，在另一個終端機視窗執行 `ollama serve` 並保持開著，再執行 `ollama pull qwen2.5:7b`。

**方法一：直接執行**（需要 Python 3.11 以上）

```zsh
final/start.sh
```

**方法二：Docker**（使用 Docker Desktop 的話，打開它即可，不需要 `colima start`）

`APP_SECRET` 是 JWT 的簽名密鑰。如果設定過根目錄 README 的 `AGENT_API_URL`，要先取消，因為容器裡的 `localhost` 是容器自己，連不到電腦上的 Ollama。

```zsh
colima start
unset AGENT_API_URL
export APP_SECRET=$(openssl rand -hex 32)
docker compose -f final/compose.yaml up --build
```

按 Ctrl-C 停止，再用 `colima stop` 關閉 Docker。使用者與任務存在 volume 裡，換掉容器資料還在；要連資料一起刪除，用 `docker compose -f final/compose.yaml down -v`。

執行測試（不需要模型；先執行過一次 `start.sh`）：

```zsh
final/.venv/bin/python -m unittest final.test_api -v
```

把使用者升為管理員，兩種執行方式的指令分別是：

```zsh
final/.venv/bin/python -m final.auth 使用者名稱
docker compose -f final/compose.yaml exec agent python -m final.auth 使用者名稱
```

## 架構

```mermaid
flowchart LR
    B[瀏覽器] -->|Bearer token| M[main.py：驗證輸入、認證、權限]
    M --> D[(SQLite)]
    M -->|背景執行| W[worker.py]
    W --> H[harness.py：執行迴圈]
    H --> O[Ollama 模型]
    H --> T[工具：read_file、http_get]
    W -->|每一步| D
    M --> L[log]
    W --> L
```

| 檔案 | 工作 |
|---|---|
| `main.py` | 接收請求、檢查輸入、決定狀態碼、給每個請求一個編號 |
| `auth.py` | 密碼雜湊、簽發與驗證 JWT |
| `database.py` | 所有 SQL |
| `worker.py` | 在背景執行 `harness.py`，把 trace 存進資料庫；`harness.py` 沒有修改 |
| `safe_http.py` | 只允許公開網址的 `http_get` |
| `logs.py` | 結構化 log |
| `static/` | 網頁，沒有使用框架 |
| `test_api.py` | 測試 |

## API

| API | 用途 | 狀態碼 |
|---|---|---|
| `GET /health` | 服務與資料庫是否正常 | 200 |
| `POST /register` | 註冊 | 201；帳號重複 409 |
| `POST /login` | 登入，取得 JWT（2 小時有效） | 200；帳號或密碼錯誤 401 |
| `GET /me` | 目前登入的使用者 | 200 |
| `POST /runs` | 送出任務，在背景執行 | 202；沒有設定金鑰 503 |
| `GET /runs` | 自己最近 50 個任務；管理員看到的是所有人最近 50 個 | 200 |
| `GET /runs/{id}` | 任務結果與每一步的紀錄 | 200；別人的任務 403；找不到 404 |

`/me` 與 `/runs` 都要登入，沒有有效的 token 就回 401。輸入格式錯誤一律回 422。啟動後可以在 http://localhost:8000/docs 試用。

模型要跑十幾秒以上，所以 `POST /runs` 先回 202 表示「收到了」，再用 `GET /runs/{id}` 查進度。

## 部署

- **映像只放需要的檔案**：`Dockerfile.dockerignore` 預設排除全部，再逐一放行，所以資料庫、金鑰與 `.venv` 不會被包進去。
- **金鑰在啟動時給**：沒有設定 `APP_SECRET` 就不會啟動。
- **不用 root 執行**：容器裡的使用者是 `appuser`。
- **健康檢查**：Docker 每 30 秒呼叫一次 `/health`，結果可用 `docker ps` 查看。
- **只開放給這台電腦**：port 綁在 `127.0.0.1`。
- **容器有自己的 localhost**：所以要用 `host.docker.internal` 才連得到電腦上的 Ollama。

## 認證與安全

- **401 與 403**：401 是「不知道你是誰」，會帶 `WWW-Authenticate: Bearer`；403 是「知道你是誰，但你不能看」。
- **密碼**：只存加了 salt 的 scrypt 雜湊，不存原文。
- **JWT**：以 HMAC-SHA256 簽名，沒有加密，任何人都能讀出內容，所以裡面只放使用者編號與時間。
- **角色**：不放在 token 裡，每次請求都查資料庫，所以修改權限會立刻生效。
- **SQL injection**：資料一律用 `?` 帶入，不拼接字串。
- **XSS**：網頁以 `textContent` 顯示內容，並以 CSP 限制只能執行自己的程式。
- **SSRF**：`http_get` 先查詢主機的位址，有任何一個不是公開位址、或是查不到，就拒絕；也不會自動跟隨轉址，避免使用者透過伺服器連到內部網路。仍有的限制見最後一節。
- **檔案**：`read_file` 只能讀 `workspace/` 裡的檔案。

## log

每個請求都有一個編號，寫在 log、Response 的 `X-Request-ID`、資料庫的 `runs.request_id`，網頁上也看得到。拿著編號就能找出整個過程：

```zsh
docker compose -f final/compose.yaml logs | grep 請求編號
```

```json
{"time": "…", "event": "request", "request_id": "dd12d6445198c112", "method": "POST", "path": "/runs", "status": 202, "ms": 4}
{"time": "…", "event": "model_response", "request_id": "dd12d6445198c112", "run_id": 1, "step": 1, "status": 200, "seconds": 3.23}
{"time": "…", "event": "tool_result", "request_id": "dd12d6445198c112", "run_id": 1, "step": 1, "tool": "read_file", "error": null}
{"time": "…", "event": "run_finished", "request_id": "dd12d6445198c112", "run_id": 1, "status": "finished", "reason": "no_tool_calls"}
```

資料庫會保存任務與每一步的完整內容，讓使用者在網頁上查看，所以請用測試資料；log 則不記任務內容、密碼、token 與金鑰。程式出錯時，Client 只會拿到編號，完整的 traceback 留在 log。

## 怎麼查到錯誤

**現象**：Week 6 第一版的示範任務（12/24，現在的示範已改用講義的任務）要檢查三個網址，程式正常結束，結束碼是 0，但報告只有第一個網址。

**查 trace**：

| 步驟 | 事件 | 內容 |
|---|---|---|
| 2 | `tool_result` | `http_get` `https://example.com`，200 |
| 3 | `model_response` | status 200，`tool_calls` 是空的，`content` 寫著「接下來，我將繼續檢查其他網址」 |
| 3 | `stop` | `no_tool_calls` |

**原因**：網路、工具與程式都沒有出錯。模型只是「說」要繼續，沒有真的要求工具；程式看到沒有 `tool_calls`，就依規則停止。

**修正**：在系統提示加上「全部項目都有結果之後才回答，不要先說接下來要做什麼」等規則。修正前 3 次都沒做完，修正後連續 5 次都完成。

**學到的事**：`no_tool_calls` 只代表模型不再要求工具，不代表任務完成。所以網頁上寫的是「已結束」，而不是「成功」。

## 已知限制

- token 在到期前無法單獨作廢；換掉 `APP_SECRET` 會讓所有人都要重新登入。
- 沒有限制登入嘗試的次數，也沒有限制每個人能送出的任務數。
- 檢查網址與實際連線之間會各查一次 DNS，無法防止對方在這段時間更換位址。
- 所有使用者共用同一個 `workspace/`。
- 目前使用 HTTP，只適合在自己的電腦上展示；對外公開時必須改用 HTTPS。
- 使用本機的 Ollama 模型，尚未以講義指定的 NVIDIA 模型執行。
