#!/usr/bin/env bash
set -eo pipefail   # 去掉 -u，避免未定义变量直接报错

########################################
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_BASE="${API_BASE:-http://localhost:8000}"
API_TOKEN="${API_TOKEN:-taodu3}"   # 也可执行时用：API_TOKEN=xxx ./e2e.sh
PORT="${PORT:-8000}"
VENV_ACTIVATE="$PROJECT_DIR/.venv/bin/activate"
UVICORN_CMD="uvicorn main:app --host 0.0.0.0 --port $PORT"

# 先给默认值，避免未定义
EPOCHS="${EPOCHS:-5}"
WINDOW="${WINDOW:-60}"
SYMBOLS_DEF=("btc" "eth" "sol")
########################################

cd "$PROJECT_DIR"

need() { command -v "$1" >/dev/null 2>&1; }
json_view() { if need jq; then jq .; else python3 -m json.tool; fi; }

echo "▶ 激活虚拟环境：$VENV_ACTIVATE"
# shellcheck disable=SC1090
source "$VENV_ACTIVATE"

# 如果端口未被占用，则后台启动 API
if lsof -i :"$PORT" >/dev/null 2>&1; then
  echo "ℹ️  端口 $PORT 已被占用，假定 API 已在运行。"
else
  echo "▶ 启动 API：$UVICORN_CMD"
  nohup bash -lc "$UVICORN_CMD" > uvicorn.log 2>&1 &
  echo "ℹ️  uvicorn 已后台启动，日志：uvicorn.log"

  echo -n "⏳ 等待 API 就绪"
  for _ in $(seq 1 30); do
    if curl -s "$API_BASE/healthz" >/dev/null; then
      echo -e "\n✅ API 就绪"
      break
    fi
    echo -n "."
    sleep 1
  done
fi

echo "▶ 健康检查：$API_BASE/healthz"
curl -s "$API_BASE/healthz" | json_view

# 构造 symbols 的 JSON 数组
SYMBOLS_JSON=$(printf '"%s",' "${SYMBOLS_DEF[@]}"); SYMBOLS_JSON="[${SYMBOLS_JSON%,}]"

echo "▶ 训练（symbols=$SYMBOLS_JSON, epochs=$EPOCHS, window=$WINDOW）"
curl -s -X POST "$API_BASE/v1/crypto/lstm/train" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"symbols\":$SYMBOLS_JSON,\"epochs\":$EPOCHS,\"window\":$WINDOW}" | json_view

echo "▶ 检查模型产物：models/"
ls -R models | sed -n '1,200p' || true

SYMS_CSV=$(IFS=, ; echo "${SYMBOLS_DEF[*]}")
echo "▶ 预测 30 天价格：$SYMS_CSV"
curl -s "$API_BASE/v1/crypto/lstm?symbols=$SYMS_CSV&n_days=30" \
  -H "Authorization: Bearer $API_TOKEN" | (need jq && jq '.[0]' || python3 -m json.tool)

echo "🎉 完成。更多日志见 uvicorn.log"
