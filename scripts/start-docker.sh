#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  cp .env.example .env
  echo "已创建 .env，请按需修改 SECRET_KEY。"
fi

USE_HARDWARE=${USE_HARDWARE:-0}
if [ "$USE_HARDWARE" = "1" ]; then
  docker compose -f docker-compose.yml -f docker-compose.hardware.yml up -d --build
else
  docker compose up -d --build
fi

echo "启动完成： http://127.0.0.1:${FRONTEND_PORT:-18086}"
