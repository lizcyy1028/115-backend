# 期末專題：可追蹤的 Agent 服務

把 Week 6 的 `harness.py` 變成網頁服務：使用者送出任務，模型在背景執行，每一步都存進資料庫，可以事後追查。

## 進度

- [x] 1. API 與資料庫
- [ ] 2. 登入與權限
- [ ] 3. 網頁畫面
- [ ] 4. Docker 與部署

## 執行方式

需要 Python 3.11 以上，以及 [Ollama](https://ollama.com) 的 `qwen2.5:7b`。以下指令都在 repo 根目錄執行。

```zsh
python3 -m venv final/.venv
final/.venv/bin/pip install -r final/requirements.txt

export NVIDIA_API_KEY=ollama-local
export AGENT_API_URL=http://localhost:11434/v1/chat/completions
export AGENT_MODEL=qwen2.5:7b
export AGENT_TEMPERATURE=0.2
final/.venv/bin/uvicorn final.main:app --port 8000
```

測試（不需要模型）：`final/.venv/bin/python -m unittest final.test_api -v`

## API

| API | 用途 | 狀態碼 |
|---|---|---|
| `GET /health` | 服務與資料庫是否正常 | 200 |
| `POST /runs` | 送出任務，在背景執行 | 202；輸入錯誤 422；沒有設定金鑰 503 |
| `GET /runs` | 最近 50 個任務 | 200 |
| `GET /runs/{id}` | 任務結果與每一步的紀錄 | 200；找不到 404 |

## 程式

| 檔案 | 工作 |
|---|---|
| `main.py` | 接收請求、檢查輸入、決定狀態碼 |
| `worker.py` | 在背景執行 `harness.py`，把 trace 存進資料庫 |
| `database.py` | SQLite：`runs` 存任務，`events` 存每一步 |
| `test_api.py` | 測試 |
