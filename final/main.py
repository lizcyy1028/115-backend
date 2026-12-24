"""期末專題：可追蹤的 Agent 服務。

啟動（在 repo 根目錄執行）：
  final/.venv/bin/uvicorn final.main:app --port 8000
"""

import contextlib
import sys
from typing import Annotated

from fastapi import BackgroundTasks, FastAPI, HTTPException, Path, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints

import harness
from final import database, worker


@contextlib.asynccontextmanager
async def lifespan(app):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    database.init()
    yield


app = FastAPI(title="可追蹤的 Agent 服務", lifespan=lifespan)

TaskText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
RunId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite 整數的上限


class RunRequest(BaseModel):
    task: TaskText
    dry_run: bool = False


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    """指出哪個欄位錯、為什麼錯，但不把使用者的輸入原樣送回去。"""
    detail = [{"loc": error["loc"], "msg": error["msg"], "type": error["type"]} for error in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@app.get("/health")
def health():
    """服務與資料庫都正常才回 200。"""
    with database.connect() as db:
        db.execute("SELECT 1 FROM runs LIMIT 1")
    return {"status": "ok", "model": harness.MODEL}


@app.post("/runs", status_code=202)
def create_run(body: RunRequest, background: BackgroundTasks, response: Response):
    """收下任務就先回 202，模型在背景執行；用 GET /runs/{id} 查進度。"""
    if not harness.API_KEY:
        raise HTTPException(503, "伺服器沒有設定 NVIDIA_API_KEY")
    run_id = database.create_run(harness.redact(body.task), body.dry_run)
    background.add_task(worker.execute_run, run_id, body.task, body.dry_run)
    response.headers["Location"] = f"/runs/{run_id}"
    return {"id": run_id, "status": "queued"}


@app.get("/runs")
def list_runs():
    return database.list_runs()


@app.get("/runs/{run_id}")
def get_run(run_id: RunId):
    run = database.get_run(run_id)
    if run is None:
        raise HTTPException(404, "找不到這個任務")
    return run
