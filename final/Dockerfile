# 在 repo 根目錄建置：docker build -f final/Dockerfile -t agent-service .
FROM python:3.12-slim

# 不產生 .pyc；log 立刻輸出，不留在緩衝區
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# 先裝套件再複製程式：只改程式時，這一層可以沿用
COPY final/requirements.txt final/requirements.txt
RUN pip install --no-cache-dir -r final/requirements.txt

COPY harness.py ./
COPY workspace ./workspace
COPY final ./final

# 不用 root 執行；資料庫放在 volume，換掉容器資料還在
RUN useradd --uid 10001 appuser && mkdir /data && chown appuser /data
ENV APP_DB_PATH=/data/app.db
VOLUME ["/data"]
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]

# APP_SECRET 與 NVIDIA_API_KEY 在啟動時給，不寫進映像
CMD ["uvicorn", "final.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
