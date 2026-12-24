#!/bin/zsh
# 在自己的電腦上啟動服務：final/start.sh
# 需要先安裝 Ollama 並下載模型：ollama pull qwen2.5:7b
set -e
cd "${0:A:h}/.."

if [[ ! -x final/.venv/bin/uvicorn ]]; then
  python3 -m venv final/.venv
  final/.venv/bin/pip install -q -r final/requirements-dev.txt
fi

# 每次啟動都換一把新的密鑰；想保留登入狀態，可以自己先設定 APP_SECRET
export APP_SECRET=${APP_SECRET:-$(openssl rand -hex 32)}
export NVIDIA_API_KEY=${NVIDIA_API_KEY:-ollama-local}
export AGENT_API_URL=${AGENT_API_URL:-http://localhost:11434/v1/chat/completions}
export AGENT_MODEL=${AGENT_MODEL:-qwen2.5:7b}
export AGENT_TEMPERATURE=${AGENT_TEMPERATURE:-0.2}

# Ollama 沒開就幫忙開，服務結束時一起關掉
if [[ $AGENT_API_URL == *localhost:11434* ]] && ! curl -s -m 2 localhost:11434/api/version >/dev/null; then
  ollama serve >/dev/null 2>&1 &
  trap "kill $!" EXIT
fi

echo "開啟 http://localhost:8000 ，按 Ctrl-C 結束"
final/.venv/bin/uvicorn final.main:app --port 8000 --no-access-log
