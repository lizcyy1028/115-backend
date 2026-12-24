"""期末專題：可追蹤的 Agent 服務。

啟動（在 repo 根目錄執行，需要先設定 APP_SECRET，見 final/README.md）：
  final/.venv/bin/uvicorn final.main:app --port 8000
"""

import contextlib
import secrets
import time
import traceback
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StringConstraints

import harness
from final import auth, database, logs, worker

STATIC = FilePath(__file__).parent / "static"


@contextlib.asynccontextmanager
async def lifespan(app):
    if len(auth.SECRET) < 32:
        raise RuntimeError("請先設定 APP_SECRET（至少 32 個字元）：export APP_SECRET=$(openssl rand -hex 32)")
    database.init()
    yield


app = FastAPI(title="可追蹤的 Agent 服務", lifespan=lifespan)

TaskText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
RunId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite 整數的上限
Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_]{3,32}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class StrictModel(BaseModel):
    """出現沒有宣告的欄位就拒絕，例如註冊時偷塞 role: admin。"""

    model_config = ConfigDict(extra="forbid")


class RunRequest(StrictModel):
    task: TaskText
    dry_run: bool = False


class Account(StrictModel):
    username: Username
    password: Password


def unauthorized(reason):
    """401 必須帶 WWW-Authenticate，告訴 Client 要用哪一種方式證明身分。"""
    return HTTPException(401, reason, headers={"WWW-Authenticate": "Bearer"})


def current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    """從 Authorization: Bearer <token> 認出使用者。需要登入的 API 都要先經過這裡。"""
    if credentials is None:
        raise unauthorized("請先登入")
    try:
        return auth.verify_token(credentials.credentials)
    except auth.AuthError as exc:
        raise unauthorized(str(exc))


CurrentUser = Annotated[database.sqlite3.Row, Depends(current_user)]


@app.middleware("http")
async def record_request(request: Request, call_next):
    """每個請求給一個編號，寫進 log，也放在 Response 的 X-Request-ID。"""
    request_id = request.state.request_id = secrets.token_hex(8)
    started = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:  # 程式沒處理到的錯誤：細節只留在 log，Client 只拿到編號
        logs.write("error", request_id=request_id, traceback=harness.redact(traceback.format_exc()))
        response = JSONResponse({"detail": "伺服器發生錯誤", "request_id": request_id}, status_code=500)
    response.headers["X-Request-ID"] = request_id
    logs.write(
        "request",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        ms=round((time.monotonic() - started) * 1000),
    )
    return response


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


@app.post("/register", status_code=201)
def register(body: Account):
    user_id = database.create_user(body.username, auth.hash_password(body.password))
    if user_id is None:
        raise HTTPException(409, "這個帳號已經有人使用")
    return {"id": user_id, "username": body.username}


@app.post("/login")
def login(body: Account):
    try:
        token = auth.login(body.username, body.password)
    except auth.AuthError as exc:
        raise unauthorized(str(exc))
    return {"access_token": token, "token_type": "bearer", "expires_in": auth.TOKEN_SECONDS}


@app.get("/me")
def me(user: CurrentUser):
    return {"username": user["username"], "role": user["role"]}


@app.post("/runs", status_code=202)
def create_run(
    body: RunRequest,
    user: CurrentUser,
    request: Request,
    background: BackgroundTasks,
    response: Response,
):
    """收下任務就先回 202，模型在背景執行；用 GET /runs/{id} 查進度。"""
    if not harness.API_KEY:
        raise HTTPException(503, "伺服器沒有設定 NVIDIA_API_KEY")
    request_id = request.state.request_id
    run_id = database.create_run(user["id"], request_id, harness.redact(body.task), body.dry_run)
    background.add_task(worker.execute_run, run_id, request_id, body.task, body.dry_run)
    response.headers["Location"] = f"/runs/{run_id}"
    return {"id": run_id, "status": "queued"}


@app.get("/runs")
def list_runs(user: CurrentUser):
    """一般使用者只看得到自己的任務，管理員看得到全部。"""
    return database.list_runs(None if user["role"] == "admin" else user["id"])


@app.get("/runs/{run_id}")
def get_run(run_id: RunId, user: CurrentUser):
    run = database.get_run(run_id)
    if run is None:
        raise HTTPException(404, "找不到這個任務")
    if run["user_id"] != user["id"] and user["role"] != "admin":
        raise HTTPException(403, "這是別人的任務")
    return run


# ---- 網頁 ----
@app.get("/", include_in_schema=False)
def index():
    """CSP 只允許載入自己的程式，就算有人在任務裡塞 script 也不會執行。"""
    headers = {"Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'"}
    return FileResponse(STATIC / "index.html", headers=headers)


app.mount("/static", StaticFiles(directory=STATIC), name="static")
