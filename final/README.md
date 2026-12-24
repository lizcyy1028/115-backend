# 期末專題：可追蹤的 Agent 服務

把 Week 6 的 `harness.py` 變成網頁服務：使用者送出任務，模型在背景執行，每一步都存進資料庫，可以事後追查。

## 進度

- [x] 1. API 與資料庫
- [x] 2. 登入與權限
- [ ] 3. 網頁畫面
- [ ] 4. Docker 與部署

## 執行方式

需要 Python 3.11 以上，以及 [Ollama](https://ollama.com) 的 `qwen2.5:7b`。以下指令都在 repo 根目錄執行。

```zsh
python3 -m venv final/.venv
final/.venv/bin/pip install -r final/requirements.txt

export APP_SECRET=$(openssl rand -hex 32)   # JWT 的簽名密鑰；換掉之後，舊的 token 全部失效
export NVIDIA_API_KEY=ollama-local
export AGENT_API_URL=http://localhost:11434/v1/chat/completions
export AGENT_MODEL=qwen2.5:7b
export AGENT_TEMPERATURE=0.2
final/.venv/bin/uvicorn final.main:app --port 8000
```

測試（不需要模型）：`final/.venv/bin/python -m unittest final.test_api -v`

把使用者升為管理員：`final/.venv/bin/python -m final.auth 使用者名稱`

啟動後可以在 http://localhost:8000/docs 試用每一個 API，或用 `curl`：

```zsh
curl -X POST localhost:8000/register -H 'Content-Type: application/json' -d '{"username":"alice","password":"自己取的密碼"}'
curl -X POST localhost:8000/login -H 'Content-Type: application/json' -d '{"username":"alice","password":"自己取的密碼"}'
curl localhost:8000/runs -H "Authorization: Bearer 上一步拿到的 access_token"
```

## API

| API | 用途 | 狀態碼 |
|---|---|---|
| `GET /health` | 服務與資料庫是否正常 | 200 |
| `POST /register` | 註冊 | 201；帳號重複 409 |
| `POST /login` | 登入，取得 JWT（2 小時有效） | 200；帳號或密碼錯誤 401 |
| `GET /me` | 目前登入的使用者 | 200 |
| `POST /runs` | 送出任務，在背景執行 | 202；沒有設定金鑰 503 |
| `GET /runs` | 自己最近 50 個任務；管理員看得到全部 | 200 |
| `GET /runs/{id}` | 任務結果與每一步的紀錄 | 200；別人的任務 403；找不到 404 |

`/me` 與 `/runs` 都要登入，沒有有效的 token 就回 401。輸入格式錯誤一律回 422。

## 認證與權限

- **401 與 403**：401 是「不知道你是誰」，會帶 `WWW-Authenticate: Bearer`；403 是「知道你是誰，但你不能看」。
- **密碼**：只存加了 salt 的 scrypt 雜湊，不存原文。
- **JWT**：以 HMAC-SHA256 簽名，沒有加密，任何人都能讀出內容，所以裡面只放使用者編號與時間。
- **角色**：不放在 token 裡，每次請求都查資料庫，所以修改權限會立刻生效。
- **註冊**：不接受沒有宣告的欄位，無法在註冊時自己加上 `role`。
- **內部網址**：`http_get` 只能連到公開的位址，也不會自動跟隨轉址，避免使用者透過伺服器連到內部網路（SSRF）。


## 程式

| 檔案 | 工作 |
|---|---|
| `main.py` | 接收請求、檢查輸入、決定狀態碼 |
| `auth.py` | 密碼雜湊、簽發與驗證 JWT |
| `safe_http.py` | 只允許公開網址的 `http_get` |
| `worker.py` | 在背景執行 `harness.py`，把 trace 存進資料庫 |
| `database.py` | SQLite：`users` 存使用者，`runs` 存任務，`events` 存每一步 |
| `test_api.py` | 測試 |

## 已知限制

- token 在到期前無法單獨作廢；換掉 `APP_SECRET` 會讓所有人都要重新登入。
- 沒有限制登入嘗試的次數，也沒有限制每個人能送出的任務數。
- 檢查網址與實際連線之間會各查一次 DNS，無法防止對方在這段時間更換位址。
- 所有使用者共用同一個 `workspace/`。
- 目前使用 HTTP，只適合在自己的電腦上展示；對外公開時必須改用 HTTPS。
